# Watch · Tourbillon 3D

Interactive, unofficial study of the Vacheron Constantin Traditionnelle 6000T and Calibre 2160. The mechanism is a parametric reconstruction, not a manufacturer drawing or a validated dynamics simulation.

## V4.2 downloads

- [Live 3D viewer](https://vc.mollylisa.com/#3d) and [Cycles gallery](https://vc.mollylisa.com/)
- [STEP assembly](https://github.com/AlexZhai008/Watch/releases/download/v4.2/VC6000T_2160_v4_2.step) · [Lossless ZIP](out/review/VC6000T_2160_v4_2.step.zip)
- [Blender HD assembly](out/review/6000T-V4.2-HD.blend) · [Inspection notes](out/review/VC6000T_2160_v4_2.md) · [Check reports](out/review/VC6000T_2160_v4_2-checks.zip)

The viewer uses the V4.2 glTF assembly with 4,024,255 triangles. The browser applies additional lighting, surface shading and movement controls at runtime.

## Web viewer

Use Node.js 22. From the web directory run npm ci and npm run dev. For production run npm run build and serve web/dist at the website root. GitHub Actions builds web and publishes only web/dist to GitHub Pages at https://vc.mollylisa.com/. The browser downloads the glTF and kinematics JSON from public/assets. The website build excludes STEP and Blender engineering files.

Middle drag to orbit and flip, Shift + middle drag to pan, wheel to zoom. The top controls switch between full watch, exposed train and transparent watch.

## Earlier engineering files

- cad/ contains the parametric model, export and verification scripts.
- out/phase2/vc6000t_full.step is the full CAD assembly.
- out/phase3/vc6000t_master.glb is the Cycles AO delivery model.
- blender/ contains the bake and audit scripts.
- docs/PHASE3.md and HANDOFF.md describe the pipeline, assumptions and validation.
- Local Blender binaries, virtual environments and node_modules are excluded.
