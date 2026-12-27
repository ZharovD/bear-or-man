# CN — muted field clothing on the tall Ranger

The existing tall male (green jacket/orange scarf) was conspicuously bright in the night forest. Current Ranger still uses the previously accepted 16-source-bone rig, geometry, animations, cloth PBR textures and distinct silhouette. This change only refines two palette colors, not the geometry or overall realism.

Actual UE renderer-enabled preflight: one mesh referencer per material, exact existing Canvas and Wool surface/normal textures and original custom material graph. Original palette jacket (.125,.220,.124), scarf (.590,.173,.060); new palette jacket (.085,.1166,.0744), scarf (.2537,.09515,.0438). V2 adjusts the original Constant3Vector inputs only; no new material nodes, textures, shader samplers, normal/roughness/specular, model/skeleton or gameplay changes. Actual save succeeded 0 errors/0 warnings; mesh and four texture package hashes unchanged. Original material hashes jacket 0403592EF38DCA15B39B34F414B97F0AFC68A1A2C38809C5CCCD0166C3C18F6F, accent 2789A5A68C085ADDCEBAD84CC4DE3FAFCACB2C143D508C3044622C8126C185FF; accepted jacket 98253A91CCBCE78E69F02777ED3122464B540CB9D01EB06B84709AAAC016D009, accent D32C10E831592CD677FDB08F53B4A1D0AF0736AC0C4B79D259EDE1F750B9CE9B. Both exact original and accepted files archived locally.

## Actual visuals

Control, V1 and V2 studio launches exit 0, each three actual FHD views and three models. All 9 pose and 18 knee markers plus showcase pass exactly match the control in V2. Same character silhouettes, texture details retained. Front display-luma jacket region 51.031→36.885 (-27.721%), scarf 110.320→78.693 (-28.668%), other characters' sampled torso MAE .468/.438. V2 vs V1 respective MAE .308/.405; appearance effectively equivalent. Final ordinary seed271828 wet forest capture exit 0, visibly muted recognizable Ranger in the cone; NPC position between independent runs varies naturally, not a matched motion comparison. Actual control and V2 studio stills and final forest still included. Character geometry remains stylized; future head/hair refinement is separate work.

## Actual performance

V1 extra wrapper was not retained: the initial static FPS drop 66.21→61.09 and reverse 65.34→62.64 motivated direct palette-only V2. V2 actual uninstrumented full-HD static/route exit 0: 314159 static 65.48 FPS, p95 16.455ms, p99 17.268ms, vs controls 66.21/65.34 FPS (p95 16.074/16.179, p99 16.514/16.694); small variable difference, no >33/50ms frames. 271828 route control 54.84→V2 55.14 FPS, p95 20.224→20.054, p99 24.140→22.892; travel147.69→147.74m, tiles9→8, both0 resets, all flashlight samples lit. No universal FPS gain, cost-free or exact route equality claim. Accepted V2 on retained visual benefit and unchanged shader graph rather than V1 extra processing.

## Collaboration

Historical developer installer is read-only unless explicitly set CN_APPLY=1 and requires exact original hashes/graph; do not blindly rerun on accepted V2. Original `Materials.json` and source .blend are historical authoring inputs, retained unchanged. Current live material palette is the V2 values above, preserve this when importing future geometry. No raw runtime logs or private info published. Do not reimport animations, skeletons or materials for later mesh-only refinement. Existing standalone CE is older and not a rebuilt CN package.
