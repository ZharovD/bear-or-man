import unreal as u
from pathlib import Path
src=Path(r'G:\Bear_or_man_UE59\Game_Assets\04_Photoscans')
base='/Game/Ravenwood'
lib=u.EditorAssetLibrary
asset=u.AssetToolsHelpers.get_asset_tools()
ed=u.MaterialEditingLibrary
texfiles={}
assert len(list(src.glob('*.jpg')))==12
for f in sorted(src.glob('*.jpg')):
    loc=base+'/PhotoscanTextures'
    tag='T_Scan_'+f.stem
    path=loc+'/'+tag
    if not lib.does_asset_exist(path):
        t=u.AssetImportTask()
        for k,v in dict(automated=True,save=True,replace_existing=False,filename=f.as_posix(),destination_path=loc,destination_name=tag,factory=u.TextureFactory()).items():
            t.set_editor_property(k,v)
        asset.import_asset_tasks([t])
    t=lib.load_asset(path)
    assert isinstance(t,u.Texture2D),path
    if f.stem.endswith('_nor_dx'):
        t.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property('srgb',False)
        t.set_editor_property('flip_green_channel',False)
    elif f.stem.endswith('_rough'):
        t.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property('srgb',False)
    assert lib.save_loaded_asset(t,False)
    texfiles[f.stem]=t
def n(m,c,x,y): return ed.create_material_expression(m,c,x,y)
def wire(a,o,b,i): assert ed.connect_material_expressions(a,o,b,i),(a,o,b,i)
def prop(a,p,o=''): assert ed.connect_material_property(a,o,p),p
def vector(m,c,x,y):
    v=n(m,u.MaterialExpressionConstant3Vector,x,y);v.set_editor_property('constant',u.LinearColor(*c,1));return v
def scalar(m,k,x,y):
    v=n(m,u.MaterialExpressionConstant,x,y);v.set_editor_property('r',k);return v
def old(path,inst=True,twosided=None):
    m=lib.load_asset(path)
    assert m,path
    ed.delete_all_material_expressions(m)
    m.set_editor_property('used_with_instanced_static_meshes',inst)
    if twosided is not None: m.set_editor_property('two_sided',twosided)
    return m
def tex(m,tx,ty):
    v=n(m,u.MaterialExpressionTextureCoordinate,-1840,-630)
    v.set_editor_property('u_tiling',tx);v.set_editor_property('v_tiling',ty)
    return v
def image(m,t,x,y,mode,uv=None):
    v=n(m,u.MaterialExpressionTextureSample,x,y);v.set_editor_property('texture',t);v.set_editor_property('sampler_type',mode)
    if uv: wire(uv,'',v,'Coordinates')
    return v
COL=u.MaterialSamplerType.SAMPLERTYPE_COLOR
NOR=u.MaterialSamplerType.SAMPLERTYPE_NORMAL
MASK=u.MaterialSamplerType.SAMPLERTYPE_MASKS
def mul(m,a,o,b,p,x,y):
    r=n(m,u.MaterialExpressionMultiply,x,y);wire(a,o,r,'A');wire(b,p,r,'B');return r
def add(m,a,o,b,p,x,y):
    r=n(m,u.MaterialExpressionAdd,x,y);wire(a,o,r,'A');wire(b,p,r,'B');return r
def mix(m,a,outa,b,outb,alpha,outalpha,x,y):
    r=n(m,u.MaterialExpressionLinearInterpolate,x,y);wire(a,outa,r,'A');wire(b,outb,r,'B');wire(alpha,outalpha,r,'Alpha');return r
def sat(m,d,x,y):
    r=n(m,u.MaterialExpressionSaturate,x,y);wire(d,'',r,'Input');return r
def save(m):
    assert lib.save_loaded_asset(m,False),m.get_name()
    u.log('RAVENWOOD_SCAN_MATERIAL '+m.get_name())
colors={'pine':(.74,.80,.83),'fir':(.78,.83,.80),'dead':(.59,.62,.65),'root':(.46,.51,.49)}
def bark(path,scan,key,scale):
    m=old(path)
    uv=tex(m,scale,scale)
    a=image(m,texfiles[scan+'_diffuse'],-1400,-700,COL,uv)
    nb=image(m,texfiles[scan+'_nor_dx'],-1400,-300,NOR,uv)
    r=image(m,texfiles[scan+'_rough'],-1400,140,MASK,uv)
    c=mul(m,a,'RGB',vector(m,colors[key],-1350,-500),'',-980,-675)
    rough=add(m,mul(m,r,'R',scalar(m,.41,-1320,310),'',-1030,162),'',scalar(m,.56,-1010,350),'',-800,162)
    prop(c,u.MaterialProperty.MP_BASE_COLOR)
    prop(nb,u.MaterialProperty.MP_NORMAL,'RGB')
    prop(rough,u.MaterialProperty.MP_ROUGHNESS)
    prop(scalar(m,.21,-690,370),u.MaterialProperty.MP_SPECULAR)
    save(m)
bark(base+'/Materials/M_Bark_Pine','pine_bark','pine',1.22)
bark(base+'/Materials/M_Bark_Spruce','tree_bark_03','fir',1.07)
bark(base+'/Materials/M_Bark_Deadwood','tree_bark_03','dead',1.20)
bark(base+'/ForestFloor/Materials/M_Raven_DampRoots','pine_bark','root',1.10)
def layers(path,bank=False):
    m=old(path,bank)
    uv=tex(m,1.08 if bank else 2.25,1.08 if bank else 2.25)
    moss='forest_leaves_02'; dry='forrest_ground_01'
    a=image(m,texfiles[moss+'_diffuse'],-1440,-700,COL,uv)
    b=image(m,texfiles[dry+'_diffuse'],-1440,-295,COL,uv)
    ac=mul(m,a,'RGB',vector(m,(.74,.81,.76),-1450,-480),'',-1070,-700)
    bc=mul(m,b,'RGB',vector(m,(.74,.71,.64),-1430,-105),'',-1060,-290)
    na=image(m,texfiles[moss+'_nor_dx'],-1440,160,NOR,uv)
    nb=image(m,texfiles[dry+'_nor_dx'],-1440,530,NOR,uv)
    ar=image(m,texfiles[moss+'_rough'],-1440,920,MASK,uv)
    br=image(m,texfiles[dry+'_rough'],-1440,1290,MASK,uv)
    if bank:
        # Pixel slope gives a continuous earthy bank, rather than orange polygons.
        normal=n(m,u.MaterialExpressionPixelNormalWS,-1460,-1010)
        z=n(m,u.MaterialExpressionComponentMask,-1240,-1000)
        for k in ('r','g','a'): z.set_editor_property(k,False)
        z.set_editor_property('b',True);wire(normal,'',z,'Input')
        inv=n(m,u.MaterialExpressionSubtract,-1020,-990);wire(scalar(m,.97,-1250,-1170),'',inv,'A');wire(z,'',inv,'B')
        slope=mul(m,inv,'',scalar(m,3.8,-1020,-1130),'',-835,-1010)
        grain=n(m,u.MaterialExpressionSubtract,-1080,-40);wire(b,'G',grain,'A');wire(scalar(m,.48,-1260,-45),'',grain,'B')
        alpha=sat(m,add(m,slope,'',grain,'',-650,-820),-425,-815);o=''
        prop(nb,u.MaterialProperty.MP_NORMAL,'RGB')
    else:
        alpha=n(m,u.MaterialExpressionVertexColor,-810,-75);o='R'
        prop(mix(m,na,'RGB',nb,'RGB',alpha,o,-230,350),u.MaterialProperty.MP_NORMAL)
    prop(mix(m,ac,'',bc,'',alpha,o,-240,-500),u.MaterialProperty.MP_BASE_COLOR)
    rough=mix(m,ar,'R',br,'R',alpha,o,-380,1060)
    prop(add(m,mul(m,rough,'',scalar(m,.37,-550,1420),'',-120,1060),'',scalar(m,.60,-100,1300),'',100,1050),
         u.MaterialProperty.MP_ROUGHNESS)
    prop(scalar(m,.20,-90,-260),u.MaterialProperty.MP_SPECULAR)
    save(m)
layers(base+'/ForestFloor/Materials/M_Forest_Ground_Blend')
layers(base+'/ForestFloor/Materials/M_Raven_WeatheredBank',True)
for kind,c in [('Pine',(.50,.62,.49)),('Spruce',(.48,.62,.49)),('Fir',(.55,.65,.49))]:
    m=old(base+'/Materials/M_Needles_'+kind,True,True)
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED)
    t=lib.load_asset(base+'/Textures/T_'+kind+'_Needles_RGBA')
    assert t,kind
    a=image(m,t,-800,-420,COL)
    prop(mul(m,a,'RGB',vector(m,c,-820,-175),'',-390,-430),u.MaterialProperty.MP_BASE_COLOR)
    prop(a,u.MaterialProperty.MP_OPACITY_MASK,'A')
    prop(scalar(m,.95,-320,-110),u.MaterialProperty.MP_ROUGHNESS)
    prop(scalar(m,.11,-320,60),u.MaterialProperty.MP_SPECULAR)
    save(m)
u.log('RAVENWOOD_PHOTOSCANS_IMPORTED')

