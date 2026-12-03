import os
import unittest
from unittest.mock import patch

from xiaoxia.web.public_urls import gallery_url, normalize_gallery_urls, public_base_url, public_domain


class PublicURLTests(unittest.TestCase):
    def test_configured_origin(self):
        with patch.dict(os.environ, {"XIAOXIA_PUBLIC_BASE_URL": " https://example.up.railway.app/ "}, clear=True):
            self.assertEqual(public_base_url(), "https://example.up.railway.app")
            self.assertEqual(public_domain(), "example.up.railway.app")
            self.assertEqual(gallery_url("photo.jpg"), "https://example.up.railway.app/gallery/photo.jpg")
            self.assertEqual(gallery_url("clip.mp4"), "https://example.up.railway.app/gallery/clip.mp4")

    def test_missing_railway_config(self):
        with patch.dict(os.environ, {"RAILWAY_PROJECT_ID": "example"}, clear=True):
            with self.assertRaises(RuntimeError):
                gallery_url("photo.jpg")

    def test_invalid_config(self):
        for origin in ("http://example.com", "https://", "https://example.com/gallery/", "https://a:b@example.com", "https://example.com?x=1", "https://example.com#x", "https://example.com:bad", "https://bad host"):
            with self.subTest(origin=origin), patch.dict(os.environ, {"XIAOXIA_PUBLIC_BASE_URL": origin}, clear=True):
                with self.assertRaises(RuntimeError):
                    public_base_url()

    def test_legacy_non_railway_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(gallery_url("photo.jpg"), "https://xiaoxia0320.zeabur.app/gallery/photo.jpg")

    def test_history_compatibility(self):
        old = "https://xiaoxia0320.zeabur.app/gallery/"
        new = "https://example.up.railway.app/gallery/"
        external = "https://external.example/gallery/a.jpg"
        nested = {"photos": [{"local_url": old + "a.jpg?x=1#v", "image_url": external}],
                  "video": old + "b.mp4", "private": "vault://clip.mp4", "local": "/data/output/a.jpg",
                  "content": '<img src="' + old + 'a.jpg"><a href=\'' + old + 'b.mp4\'>video</a>',
                  "external_query": "https://external.example/?url=" + old + "a.jpg",
                  "other_route": "https://xiaoxia0320.zeabur.app/api/status", "flag": True, "empty": None}
        with patch.dict(os.environ, {"XIAOXIA_PUBLIC_BASE_URL": "https://example.up.railway.app"}, clear=True):
            result = normalize_gallery_urls(nested)
            self.assertEqual(result["photos"][0]["local_url"], new + "a.jpg?x=1#v")
            self.assertEqual(result["photos"][0]["image_url"], external)
            self.assertEqual(result["video"], new + "b.mp4")
            self.assertEqual(result["content"], '<img src="' + new + 'a.jpg"><a href=\'' + new + 'b.mp4\'>video</a>')
            for key in ("private", "local", "external_query", "other_route", "flag", "empty"):
                self.assertEqual(result[key], nested[key])
            self.assertEqual(nested["video"], old + "b.mp4")
            self.assertEqual(normalize_gallery_urls(result), result)


if __name__ == "__main__":
    unittest.main()
