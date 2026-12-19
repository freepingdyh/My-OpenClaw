import ast, json, sys, tempfile, shutil
from pathlib import Path
base=Path('xiaoxia/serverless')
sys.path.insert(0,str(base.resolve()))
from qwen21_guard import install
class ReachedServer(Exception): pass
def stop(*a,**kw): raise ReachedServer
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)/'handler.py'
    shutil.copyfile(sys.argv[1],p)
    install(p)
    tree=ast.parse(p.read_text())
    tree.body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('validate_input','handler')]
    ns=dict(is_network_volume_debug_enabled=lambda:False,json=json,check_server=stop,COMFY_HOST='mock',COMFY_API_AVAILABLE_INTERVAL_MS=1,COMFY_API_AVAILABLE_MAX_RETRIES=1)
    exec(compile(tree,'handler.py','exec'),ns)
scene=json.loads((base/'workflows/qwen21_reference_scene_api.json').read_text())
refs=[n['inputs']['image'] for n in scene.values() if n['class_type']=='LoadImage']
assert len(refs)==3
special={**scene,'extra1':dict(class_type='LoadImage',inputs=dict(image='image_5_body_half.png')),'extra2':dict(class_type='LoadImage',inputs=dict(image='image_6_body_clothed.png'))}
five=refs+['image_5_body_half.png','image_6_body_clothed.png']
def test(label,w,names,ok,data='YQ=='):
    try:
        result=ns['handler']({'id':'mock','input':dict(workflow=w,images=[dict(name=n,image=data) for n in names])})
    except ReachedServer:
        assert ok
    else:
        assert not ok and result['error'].startswith('QWEN21:'),result
    print('PASS',label)
test('scene',scene,refs,True)
test('synthetic five slots',special,five,True)
test('same names changed data',scene,refs,True,'Yg==')
test('missing after valid job',scene,refs[:-1],False)
test('single source only',special,['image_1.png'],False)
test('no images',scene,[],False)
test('duplicate',scene,refs+refs[:1],False)
test('empty image',scene,refs,False,'')
test('bad path',scene,refs+['../a.png'],False)
