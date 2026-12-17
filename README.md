# Watch · Tourbillon 3D

Interactive, unofficial study of the Vacheron Constantin Traditionnelle 6000T and Calibre 2160. The mechanism is a parametric reconstruction, not a manufacturer drawing or a validated dynamics simulation.

## Web viewer

Use Node.js 22. From the web directory run npm ci and npm run dev. For production run npm run build and serve web/dist at the website root. Vercel root directory is web, framework Vite. The browser downloads the GLB and kinematics JSON from public/assets. STEP files stay outside the public directory.

Middle drag to orbit and flip, Shift + middle drag to pan, wheel to zoom. The top controls switch between full watch, exposed train and transparent watch.

## Engineering files

- cad/ contains the parametric model, export and verification scripts.
- out/phase2/vc6000t_full.step is the full CAD assembly.
- out/phase3/vc6000t_master.glb is the Cycles AO delivery model.
- blender/ contains the bake and audit scripts.
- docs/PHASE3.md and HANDOFF.md describe the pipeline, assumptions and validation.
- Local Blender binaries, virtual environments and node_modules are excluded.
