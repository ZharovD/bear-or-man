RAVENWOOD - six conifer assets, metric scale, base pivot, Z up.
Two tall sparse pines, two dense spruce, one wide fir and one standing dead snag.
Each FBX contains a single mesh with separate bark and foliage material slots and UVs.
UE5: import the FBX static meshes and the supplied PNG textures separately. Assign a Masked, Two Sided foliage material to each M_Needles slot: RGB -> Base Color, A -> Opacity Mask. Start near 0.42 for opacity clip; inspect shadows and adjust for your scene. Bark: use the paired BaseColor and Normal textures. Normal PNGs use +Y (OpenGL); enable Flip Green Channel on import if using the default DirectX convention in Unreal. Keep the texture RGB in sRGB and normal maps non-color.
For dense shade, overlap the broad crowns and use the sparse pines at the edges. Shadow density depends on clustering, light angle and engine settings.
The .blend includes the six source models, packed textures, and a separate forest mood demo scene.
FBX reimport verified in Blender. Not tested in Unreal; wind, collision, PCG and demo environment assets are not included in the FBX pack.

FBX folder: full-resolution meshes. LOD1 folder: matching reduced-geometry FBXs with the same UVs and foliage layout. Add as custom LOD1 manually if desired; asset setup, opacity cost, and performance must be evaluated inside your project.
Shade_Test.json: model-space ray test with alpha cutout 0.42, nine trees, 7.5 m grid spacing. Reports number of sample points with no direct line to sun. This is not a measurement of total illumination or a test of Unreal lighting.
