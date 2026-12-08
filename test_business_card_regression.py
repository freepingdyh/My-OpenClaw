import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from business_card_service import BusinessCardService, GoogleWorkspaceClient, HISTORY_HEADERS, MAIN_HEADERS

class QueryTests(unittest.TestCase):
    def setUp(self):
        self.service = BusinessCardService.__new__(BusinessCardService)
        self.service.query_max_results = 8
        self.rows = [{"name_zh": f"測試{i:02}", "primary_organization": "財團法人金屬工業研究發展中心", "personal_note": "測試" * 45} for i in range(25)]
        self.rows.append({"name_zh": "其他", "primary_organization": "其他機構", "personal_note": "金屬中心"})
        self.query = {"filters": {"organization": "金屬中心"}, "query_type": "list"}

    def test_all_matches_and_alias(self):
        rows = self.service._search_rows(self.rows, self.query)
        self.assertEqual(len(rows), 25)
        self.assertEqual(rows[-1]["name_zh"], "測試24")
        self.assertEqual(self.service._search_rows(self.rows, {}), [])
        for alias in ("MIRDC", "金屬中心"):
            self.assertEqual(len(self.service._search_rows([{"primary_organization": alias}], self.query)), 1)

    def test_pagination_and_total(self):
        rows = self.service._search_rows(self.rows, self.query)
        query = dict(self.query, total_matches=len(rows))
        text = self.service._format_query_results(rows, query)
        chunks = self.service._query_chunks(text)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(c) <= 1800 for c in chunks))
        self.assertIn("25. **測試24**", "\n".join(chunks))
        truncated = self.service._format_query_results(rows[:8], query)
        self.assertIn("找到 25 位", truncated)
        self.assertIn("目前顯示前 8 位", truncated)

    def test_confirmation_text(self):
        row = {"name_zh": "測試人", "primary_organization": "測試機構"}
        text = self.service._possible_match_text(row, [row], exact_match=True)
        self.assertIn("測試人的名片已輸入過，是否取代既有名片？", text)
        self.assertIn("尚未寫入新名片", text)
        self.assertIn("取消", text)

class SchemaTests(unittest.IsolatedAsyncioTestCase):
    def make_client(self, headers, row, column_count=None):
        client = GoogleWorkspaceClient.__new__(GoogleWorkspaceClient)
        client.spreadsheet_id = "test"
        client._schema_lock = asyncio.Lock()
        client._formatted_sheet_names = set()
        self.headers = list(headers)
        self.row = list(row)
        self.writes = []
        count = column_count or len(headers) + 2
        async def request(method, url, **kwargs):
            if method == "GET" and "/values/" in url:
                return {"values": [list(self.headers), list(self.row)]}
            if method == "GET":
                return {"sheets": [{"properties": {"sheetId": 1, "title": "History", "gridProperties": {"columnCount": count}}}]}
            self.writes.append(kwargs["json"])
            change = kwargs["json"]["requests"][-1]["updateCells"]
            self.assertEqual(change["start"]["columnIndex"], len(self.headers))
            self.headers.append(change["rows"][0]["values"][0]["userEnteredValue"]["stringValue"])
            return {}
        async def read_table(sheet):
            return list(self.headers), []
        client._request_json = request
        client.read_table = read_table
        return client

    async def test_legacy_upgrade_idempotent(self):
        headers = [h for h in HISTORY_HEADERS if h != "personal_note"]
        original = ["synthetic"] * len(headers)
        client = self.make_client(headers, original, len(headers))
        self.assertEqual(await client.ensure_history_personal_note("History"), headers + ["personal_note"])
        self.assertEqual(await client.ensure_history_personal_note("History"), headers + ["personal_note"])
        self.assertEqual(len(self.writes), 1)
        self.assertIn("appendDimension", self.writes[0]["requests"][0])
        self.assertEqual(self.row, original)

    async def test_unknown_schema_and_occupied_column_blocked(self):
        headers = [h for h in HISTORY_HEADERS if h != "personal_note"]
        for h, row in ((headers[:-1], []), (headers, [""] * len(headers) + ["occupied"])):
            client = self.make_client(h, row)
            with self.assertRaises(RuntimeError):
                await client.ensure_history_personal_note("History")
            self.assertEqual(self.writes, [])

class QueryIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_all_query_and_cross_chunk_selection(self):
        service = BusinessCardService.__new__(BusinessCardService)
        service.config_errors = []
        service.gemini = object()
        service.main_sheet = "Main"
        service.query_sessions = {}
        service.query_session_minutes = 10
        service.query_max_results = 8
        rows = [{"name_zh": f"測試{i:02}", "primary_organization": "財團法人金屬工業研究發展中心", "personal_note": "測試" * 45} for i in range(25)]
        rows.append({"name_zh": "其他", "primary_organization": "其他機構"})
        service.google = SimpleNamespace(read_table=AsyncMock(return_value=(MAIN_HEADERS, rows)))
        service._classify_text_query = AsyncMock(side_effect=AssertionError("explicit MIRDC list should not need LLM"))
        service._contact_summary = lambda row, include_links=True: row["name_zh"]
        message = SimpleNamespace(content="幫我叫出所有金屬中心的名片", channel=SimpleNamespace(id=1, send=AsyncMock()), author=SimpleNamespace(id=2))
        self.assertTrue(await service.handle_text_query(message))
        output = "\n".join(c.args[0] for c in message.channel.send.await_args_list)
        self.assertIn("找到 25 位", output)
        self.assertIn("25. **測試24**", output)
        self.assertNotIn("**其他**", output)
        self.assertGreater(message.channel.send.await_count, 1)
        message.content = "顯示第 25 位的資料"
        self.assertTrue(await service.handle_text_query(message))
        self.assertIn("測試24", message.channel.send.await_args.args[0])

if __name__ == "__main__":
    unittest.main()
