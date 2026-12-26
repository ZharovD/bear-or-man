import unreal as u,json
for ident in ('CH_Tall_Ranger','CH_Broad_Craftsman','CH_Average_Traveler'):
 path=f'/Game/Ravenwood/Enemies/{ident}/{ident}_Idle'
 a=u.EditorAssetLibrary.load_asset(path)
 assert isinstance(a,u.AnimSequence)
 result={'id':ident,'length':a.get_play_length()}
 for fn in ('get_number_of_sampled_keys','get_number_of_keys'):
  try: result[fn]=getattr(a,fn)()
  except Exception as e:result[fn]=str(e)
 try:
  model=a.get_editor_property('data_model_interface'); rate=model.get_frame_rate()
  result['data_model']={'keys':model.get_number_of_keys(),'frames':model.get_number_of_frames(),'rate':[rate.get_editor_property('numerator'),rate.get_editor_property('denominator')]}
 except Exception as e:result['data_model_error']=str(e)
 for cname in ('AnimationLibrary','AnimationBlueprintLibrary'):
  obj=getattr(u,cname,None)
  for fn in ('get_num_frames','get_number_of_frames','get_num_keys'):
   try:result[cname+'.'+fn]=getattr(obj,fn)(a)
   except Exception as e:result[cname+'.'+fn]=str(e)
 u.log('RAVEN_AY_OLD_IDLE_ACTUAL '+json.dumps(result))
