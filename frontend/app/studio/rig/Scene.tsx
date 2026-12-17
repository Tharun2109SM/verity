"use client";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { OrthographicCamera } from "@react-three/drei";
import { useMemo, useRef, useEffect } from "react";
import * as T from "three";
import { build } from "./build";
import { studioLight } from "./materials";
type Props = {
  active: boolean;
  progress: React.RefObject<number>;
  onReady: () => void;
  onFail: () => void;
  reduced: boolean;
  low: boolean;
  paused: boolean;
  angle: number;
};
function Machine({
  active,
  progress,
  onReady,
  onFail,
  reduced,
  low,
  angle,
}: Props) {
  const cam = useRef<T.OrthographicCamera>(null);
  const { scene, gl, size, invalidate } = useThree();
  const env = useMemo(() => studioLight(low), [low]);
  const { root, scanner, green } = useMemo(() => build(low), [low]);
  const initialized = useRef(false),
    phase = useRef(0),
    offset = useRef(0);
  useEffect(() => {
    scene.environment = env;
    scene.environmentIntensity = 0.6;
    const canvas = gl.domElement;
    canvas.addEventListener("webglcontextlost", onFail);
    invalidate();
    return () => {
      canvas.removeEventListener("webglcontextlost", onFail);
      scene.environment = null;
      env.dispose();
    };
  }, [scene, gl, env, invalidate, onFail]);
  useEffect(
    () => () => {
      root.traverse((o) => {
        if (o instanceof T.Mesh) {
          o.geometry.dispose();
          o.material.map?.dispose();
          o.material.dispose();
        }
      });
    },
    [root],
  );
  useEffect(() => {
    invalidate();
  }, [angle, active, invalidate]);
  useFrame(({ pointer }, dt) => {
    const c = cam.current;
    if (!c) return;
    const p = reduced ? 0 : progress.current;
    const t = Math.min(dt, 0.056);
    if (!reduced) phase.current += t * (active ? 4.8 : 0.91);
    const u = 0.41 + 0.23 * Math.sin(phase.current);
    scanner.position.set(
      -0.76 + 1.08 * u + 0.85 * u ** 4,
      0.09 + 1.62 * (1 - u) ** 2,
      0,
    );
    scanner.rotation.z = Math.atan2(-3.24 * (1 - u), 1.08 + 3.4 * u ** 3);
    green.intensity = active ? 2.3 : 1.28;
    offset.current = reduced
      ? angle
      : T.MathUtils.damp(
          offset.current,
          angle + (low ? 0 : pointer.x * 0.05),
          4.8,
          t,
        );
    const a = 0.77 + offset.current,
      el = 0.565 + 0.305 * p + (reduced || low ? 0 : pointer.y * 0.019);
    const target = new T.Vector3(
      -0.31 * (1 - p),
      0.05 + 0.47 * p,
      0.24 * (1 - p),
    );
    c.position
      .set(
        18 * Math.sin(a) * Math.cos(el),
        18 * Math.sin(el),
        18 * Math.cos(a) * Math.cos(el),
      )
      .add(target);
    c.lookAt(target);
    c.zoom = Math.min(size.width / 11.82, size.height / 8.91) * (1 + p * 0.58);
    c.updateProjectionMatrix();
    if (!initialized.current) {
      initialized.current = true;
      requestAnimationFrame(() => {
        if (gl.info.render.calls > 0 && !gl.getContext().isContextLost())
          onReady();
        else onFail();
      });
    }
  });
  return (
    <>
      <OrthographicCamera
        makeDefault
        ref={cam}
        position={[10, 9, 10]}
        near={0.1}
        far={55}
      />
      <hemisphereLight args={["#fffffc", "#dbc299", 0.84]} />
      <directionalLight
        color="#fff1da"
        position={[-5, 9, 2]}
        intensity={2.36}
        castShadow
        shadow-mapSize-width={low ? 512 : 1536}
        shadow-mapSize-height={low ? 512 : 1536}
        shadow-camera-left={-7}
        shadow-camera-right={7}
        shadow-camera-top={7}
        shadow-camera-bottom={-7}
        shadow-normalBias={0.015}
        shadow-bias={-0.00018}
        shadow-radius={3}
      />
      <primitive object={root} />
    </>
  );
}
export default function Scene(props: Props) {
  return (
    <Canvas
      dpr={[props.low ? 1.15 : 1.35, props.low ? 1.35 : 1.65]}
      orthographic
      frameloop={props.paused ? "never" : props.reduced ? "demand" : "always"}
      shadows="percentage"
      gl={{
        alpha: true,
        antialias: true,
        powerPreference: "low-power",
        toneMapping: T.ACESFilmicToneMapping,
        toneMappingExposure: 1,
      }}
      fallback={null}
    >
      <Machine {...props} />
    </Canvas>
  );
}
