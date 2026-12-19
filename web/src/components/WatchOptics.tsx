import { useEffect, useMemo } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { FullScreenQuad } from 'three/examples/jsm/postprocessing/Pass.js';

// Work on the resolved colour and depth buffers. No second geometry pass or
// per-frame traversal of the 3.16 million triangles is needed for contact shading.
const fragmentShader = `
  varying vec2 st;
  uniform sampler2D beauty, zBuffer;
  uniform vec2 texel, clipRange;
  uniform float focalPx, strength, macro, dark;
  float distanceAt(vec2 p) {
    return clipRange.x * clipRange.y / mix(clipRange.y, clipRange.x, texture2D(zBuffer, p).x);
  }
  float slope(vec2 dir, float z) {
    float plus = distanceAt(st + dir) - z;
    float minus = z - distanceAt(st - dir);
    return abs(plus) < abs(minus) ? plus : minus;
  }
  void main() {
    vec3 rgb = texture2D(beauty, st).rgb;
    float z = distanceAt(st);
    float corner = dot(st - .5, st - .5);
    float noise = fract(52.982 * fract(dot(gl_FragCoord.xy, vec2(.06711056,.00583715))));
    if (z > clipRange.y - .5) {
      if (dark > .5) {
        float silk = 1. - smoothstep(.03,.72,length(st - vec2(.61,.66)));
        // Preserve partial MSAA coverage at the edges of fine teeth.
        rgb += mix(vec3(.003,.0028,.003), vec3(.031,.026,.025), silk);
      }
    } else if (strength > 0. && z < 310.) {
      // Radii in mm prevent large halos in the tourbillon aperture. Reject
      // depth breaks and estimate local tilt from the more continuous side.
      float spacing = z / focalPx;
      vec2 dz = vec2(slope(vec2(texel.x,0.), z), slope(vec2(0.,texel.y),z));
      vec3 n = normalize(vec3(dz, spacing));
      float a = noise * 6.283185;
      vec2 dir = vec2(cos(a),sin(a));
      mat2 spiral = mat2(-.737369,.67549,-.67549,-.737369);
      float shade = 0.;
      float blur = 0.;
      if (macro > .5 && z < 60.) {
        float focus = distanceAt(vec2(.5));
        if (focus < 60.) blur = smoothstep(1., 5., abs(z-focus)) * min(1.8, .0011*focalPx);
      }
      float weight = 1.;
      for (int i=0; i<14; ++i) {
        dir = spiral * dir;
        float t = (float(i)+.55)/14.;
        vec2 px = round(dir * (1.2 + t*t * min(44., 1.45/spacing)));
        float delta = z - distanceAt(st + texel*px);
        vec3 offset = vec3(px * spacing,delta);
        float range = length(offset);
        float horizon = max(0., (dot(offset,n) - .009) / max(range,.001) - .095);
        shade += horizon * (1. - smoothstep(.22, 1.65, range));
        if (blur > .22) {
          vec2 sampleUV = st + texel * dir * (sqrt(t)*blur);
          float w = 1. - smoothstep(.2, 1.2, z - distanceAt(sampleUV));
          rgb += texture2D(beauty,sampleUV).rgb * w;
          weight += w;
        }
      }
      rgb *= (1. - min(.50, shade * strength / 14.)) / weight;
    }
    gl_FragColor = vec4(rgb * (1. - .33 * corner), 1.);
    #include <tonemapping_fragment>
    // Medium-high contrast with a restrained toe to retain the dark leather.
    vec3 c = gl_FragColor.rgb;
    float luma = dot(c,vec3(.2126,.7152,.0722));
    c = max(mix(vec3(luma), c, 1.17),vec3(0.));
    gl_FragColor.rgb = pow(c, vec3(1.13)) * 1.14;
    #include <colorspace_fragment>
    gl_FragColor.rgb += (noise-.5) / 255.;
  }`;

export function WatchOptics({ macro, dark, transparent }: {
  macro: boolean; dark: boolean; transparent: boolean;
}) {
  const gl = useThree(s => s.gl);
  const pass = useMemo(() => {
    if (!gl.extensions.has('EXT_color_buffer_float')) return null;
    const ctx = gl.getContext() as WebGL2RenderingContext;
    const counts: Int32Array = ctx.getInternalformatParameter(ctx.RENDERBUFFER, ctx.RGBA16F, ctx.SAMPLES);
    const samples = counts?.find(n => n <= 4 && n > 0);
    if (!samples) return null;
    const target = new THREE.WebGLRenderTarget(1, 1, {
      type: THREE.HalfFloatType, depthTexture: new THREE.DepthTexture(1, 1),
      samples,
    });
    const uniforms = {
      beauty: { value: target.texture }, zBuffer: { value: target.depthTexture },
      texel: { value: new THREE.Vector2() }, clipRange: { value: new THREE.Vector2() },
      focalPx: { value: 0 }, strength: { value: 0 }, macro: { value: 0 }, dark: { value: 0 },
    };
    const material = new THREE.ShaderMaterial({
      uniforms, depthTest: false, depthWrite: false, fragmentShader,
      vertexShader: 'varying vec2 st; void main(){st=uv; gl_Position=vec4(position.xy,0.,1.);}',
    });
    return { target, uniforms, material, quad: new FullScreenQuad(material) };
  }, [gl]);
  useEffect(() => () => {
    pass?.quad.dispose();
    pass?.material.dispose();
    pass?.target.dispose();
  }, [pass]);
  useFrame(({ scene, camera }) => {
    const { width, height } = gl.domElement;
    if (!pass || !width || !height || width * height > 3200000 || gl.xr.isPresenting) {
      gl.render(scene, camera);
      return;
    }
    const { target, uniforms: u, quad } = pass;
    target.setSize(width, height);
    u.texel.value.set(1 / width, 1 / height);
    u.clipRange.value.set(camera.near, camera.far);
    u.focalPx.value = height * .5 * camera.projectionMatrix.elements[5];
    u.strength.value = transparent ? 0 : 1.75;
    u.macro.value = Number(macro);
    u.dark.value = Number(dark);
    gl.setRenderTarget(target);
    gl.render(scene, camera);
    gl.setRenderTarget(null);
    quad.render(gl);
  }, 1);
  return null;
}
