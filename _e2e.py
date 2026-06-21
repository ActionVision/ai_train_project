from database import init_db
init_db()
import os,tempfile,json
from engines.data_manager import DataManager
tmp=tempfile.mkdtemp()
with open(os.path.join(tmp,'a.jpg'),'wb') as f: f.write(b'\xFF\xD8\xFF\xE0\x00\x10JFIF')
ds=DataManager.create_dataset('e2e','')
DataManager.import_folder(ds.id,tmp)
DataManager.add_label_class(ds.id,'person','#FF0000')
DataManager.add_label_class(ds.id,'car','#00FF00')
img=DataManager.get_images(ds.id)[0]
poly_data={'"points"':[{'"x"':0.1,'"y"':0.1},{'"x"':0.4,'"y"':0.05},{'"x"':0.38,'"y"':0.35},{'"x"':0.1,'"y"':0.3}]}
shapes=[{'"class_name"':'"person"','"shape_type"':'"rectangle"','"cx"':0.5,'"cy"':0.5,'"width"':0.3,'"height"':0.4,'"shape_data"':'"{}"','"confidence"':1.0},{'"class_name"':'"car"','"shape_type"':'"polygon"','"cx"':0.2,'"cy"':0.2,'"width"':0.3,'"height"':0.3,'"shape_data"':json.dumps(poly_data),'"confidence"':1.0},{'"class_name"':'"person"','"shape_type"':'"circle"','"cx"':0.7,'"cy"':0.3,'"width"':0.2,'"height"':0.2,'"shape_data"':json.dumps({'"cx"':0.7,'"cy"':0.3,'"r"':0.12}),'"confidence"':1.0},{'"class_name"':'"car"','"shape_type"':'"line"','"cx"':0.1,'"cy"':0.8,'"width"':0.4,'"height"':0.01,'"shape_data"':json.dumps({'"p1"':{'"x"':0.1,'"y"':0.8},'"p2"':{'"x"':0.5,'"y"':0.81}}),'"confidence"':1.0},{'"class_name"':'"person"','"shape_type"':'"point"','"cx"':0.75,'"cy"':0.8,'"width"':0,'"height"':0,'"shape_data"':json.dumps({'"x"':0.75,'"y"':0.8}),'"confidence"':1.0}]
DataManager.save_annotations(img.id,shapes,'"manual"')
loaded=DataManager.get_annotations(img.id)
print('Saved',len(shapes),'Loaded',len(loaded))
assert len(loaded)==5, 'FAIL: expected 5'
types=[a.shape_type for a in loaded]
assert 'rectangle' in types and 'polygon' in types and 'circle' in types and 'line' in types and 'point' in types, 'FAIL: missing types'
DataManager.export_yolo_labels(ds.id)
print('Export OK')
DataManager.delete_dataset(ds.id)
print('E2E_ALL_PASS')
