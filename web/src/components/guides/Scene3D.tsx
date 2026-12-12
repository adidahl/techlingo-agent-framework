'use client';

import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import styles from './GuideStudio.module.css';

interface SceneObject {
    id: string;
    primitive: 'sphere' | 'cube' | 'plane' | 'arrow' | 'point' | 'label';
    label: string;
    position: [number, number, number];
    scale?: [number, number, number];
    color_role?: string;
}

interface SceneBlock {
    scene_id: string;
    title: string;
    alt: string;
    long_description: string;
    objects: SceneObject[];
    connections?: Array<{ source: string; target: string; label?: string }>;
    camera?: {
        position: [number, number, number];
        target: [number, number, number];
        min_distance: number;
        max_distance: number;
    };
    steps?: Array<{ title: string; explanation: string; highlight_object_ids: string[] }>;
}

const roleColors: Record<string, number> = {
    primary: 0x4f46e5,
    secondary: 0x3196b7,
    accent: 0xe58a35,
    muted: 0x8b90a0,
    positive: 0x278a61,
    warning: 0xb66a17,
};

function geometryFor(item: SceneObject): THREE.BufferGeometry {
    if (item.primitive === 'cube') return new THREE.BoxGeometry(1, 1, 1);
    if (item.primitive === 'plane') return new THREE.PlaneGeometry(1.4, 1);
    if (item.primitive === 'arrow') return new THREE.ConeGeometry(.28, .9, 20);
    return new THREE.SphereGeometry(item.primitive === 'point' || item.primitive === 'label' ? .16 : .42, 24, 16);
}

function labelSprite(label: string, theme: 'light' | 'dark'): THREE.Sprite {
    const canvas = document.createElement('canvas');
    canvas.width = 640;
    canvas.height = 144;
    const context = canvas.getContext('2d');
    if (context) {
        context.fillStyle = theme === 'dark' ? 'rgba(18,19,24,.94)' : 'rgba(255,255,255,.94)';
        context.beginPath();
        context.roundRect(8, 8, 624, 128, 24);
        context.fill();
        context.strokeStyle = theme === 'dark' ? '#3b3e48' : '#d9dce2';
        context.lineWidth = 3;
        context.stroke();
        context.fillStyle = theme === 'dark' ? '#f4f5f8' : '#111318';
        context.font = '700 28px system-ui, -apple-system, sans-serif';
        context.textAlign = 'center';
        context.textBaseline = 'middle';
        const words = label.split(' ');
        const midpoint = Math.ceil(words.length / 2);
        const lines = label.length > 24 ? [words.slice(0, midpoint).join(' '), words.slice(midpoint).join(' ')] : [label];
        lines.forEach((line, index) => context.fillText(line.slice(0, 38), 320, lines.length === 1 ? 72 : 54 + index * 38));
    }
    const texture = new THREE.CanvasTexture(canvas);
    texture.colorSpace = THREE.SRGBColorSpace;
    const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: texture, transparent: true, depthTest: false }));
    sprite.scale.set(3.4, .76, 1);
    return sprite;
}

export function Scene3D({ block, active, theme, poster, onActivate }: { block: SceneBlock; active: boolean; theme: 'light' | 'dark'; poster?: string | null; onActivate: () => void }) {
    const host = useRef<HTMLDivElement>(null);
    const [failed, setFailed] = useState(false);
    const [step, setStep] = useState(0);
    const [selected, setSelected] = useState<string | null>(null);
    const [resetKey, setResetKey] = useState(0);
    const currentStep = block.steps?.[step];

    useEffect(() => {
        if (!active || !host.current) return;
        const container = host.current;
        let frame = 0;
        try {
            const tokens = getComputedStyle(container);
            const tokenColor = (name: string, fallback: number) => {
                const value = tokens.getPropertyValue(name).trim();
                return value ? new THREE.Color(value).getHex() : fallback;
            };
            const sceneColors = {
                ...roleColors,
                primary: tokenColor('--accent', roleColors.primary),
                accent: tokenColor('--accent', roleColors.accent),
                muted: tokenColor('--muted', roleColors.muted),
            };
            const scene = new THREE.Scene();
            scene.background = new THREE.Color(tokenColor('--soft', 0xf4f5f7));
            const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 100);
            const cameraPosition = block.camera?.position || [0, 2.5, 8];
            const cameraTarget = block.camera?.target || [0, 0, 0];
            camera.position.set(...cameraPosition);
            const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
            renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
            renderer.domElement.tabIndex = 0;
            container.replaceChildren(renderer.domElement);
            const controls = new OrbitControls(camera, renderer.domElement);
            controls.target.set(...cameraTarget);
            controls.enableDamping = true;
            controls.minDistance = block.camera?.min_distance || 3;
            controls.maxDistance = block.camera?.max_distance || 14;
            scene.add(new THREE.HemisphereLight(0xffffff, 0x282b38, 2.2));
            const light = new THREE.DirectionalLight(0xffffff, 2.5);
            light.position.set(4, 7, 5);
            scene.add(light);
            const objects = new Map<string, THREE.Mesh>();
            const highlighted = new Set(currentStep?.highlight_object_ids || []);
            block.objects.forEach((item) => {
                const material = new THREE.MeshStandardMaterial({
                    color: sceneColors[item.color_role as keyof typeof sceneColors] || sceneColors.primary,
                    emissive: highlighted.has(item.id) ? 0x6159d9 : 0x000000,
                    emissiveIntensity: highlighted.has(item.id) ? .65 : 0,
                    roughness: .56,
                    metalness: .06,
                });
                const mesh = new THREE.Mesh(geometryFor(item), material);
                mesh.position.set(...item.position);
                mesh.scale.set(...(item.scale || [1, 1, 1]));
                mesh.userData = { label: item.label, objectId: item.id };
                scene.add(mesh);
                objects.set(item.id, mesh);
                const label = labelSprite(item.label, theme);
                label.position.copy(mesh.position).add(new THREE.Vector3(0, .8, 0));
                scene.add(label);
            });
            (block.connections || []).forEach((connection) => {
                const source = objects.get(connection.source);
                const target = objects.get(connection.target);
                if (!source || !target) return;
                const line = new THREE.Line(
                    new THREE.BufferGeometry().setFromPoints([source.position.clone(), target.position.clone()]),
                    new THREE.LineBasicMaterial({ color: 0x7c8190, transparent: true, opacity: .72 }),
                );
                scene.add(line);
            });
            const resize = () => {
                const width = Math.max(1, container.clientWidth);
                const height = Math.max(260, container.clientHeight);
                camera.aspect = width / height;
                camera.updateProjectionMatrix();
                renderer.setSize(width, height, false);
            };
            const observer = new ResizeObserver(resize);
            observer.observe(container);
            resize();
            const raycaster = new THREE.Raycaster();
            const pointer = new THREE.Vector2();
            const selectObject = (event: PointerEvent) => {
                const bounds = renderer.domElement.getBoundingClientRect();
                pointer.x = ((event.clientX - bounds.left) / bounds.width) * 2 - 1;
                pointer.y = -((event.clientY - bounds.top) / bounds.height) * 2 + 1;
                raycaster.setFromCamera(pointer, camera);
                const hit = raycaster.intersectObjects(Array.from(objects.values()))[0];
                setSelected(hit?.object.userData.label || null);
            };
            renderer.domElement.addEventListener('pointerup', selectObject);
            const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
            const animate = () => {
                controls.update();
                if (!reducedMotion) scene.rotation.y += .0008;
                renderer.render(scene, camera);
                frame = requestAnimationFrame(animate);
            };
            animate();
            return () => {
                cancelAnimationFrame(frame);
                observer.disconnect();
                renderer.domElement.removeEventListener('pointerup', selectObject);
                controls.dispose();
                scene.traverse((object) => {
                    const mesh = object as THREE.Mesh;
                    mesh.geometry?.dispose?.();
                    const material = mesh.material as THREE.Material | undefined;
                    const texture = (material as THREE.SpriteMaterial | undefined)?.map;
                    texture?.dispose?.();
                    material?.dispose?.();
                });
                renderer.dispose();
                container.replaceChildren();
            };
        } catch {
            const update = window.setTimeout(() => setFailed(true), 0);
            return () => window.clearTimeout(update);
        }
    }, [active, block, currentStep, resetKey, theme]);

    if (!active || failed) {
        return (
            <div className={styles.sceneFallback} role={poster ? undefined : 'img'} aria-label={poster ? undefined : block.alt}>
                {poster && <img className={styles.scenePoster} src={poster} alt={block.alt} />}
                <p>{block.long_description}</p>
                {!failed && <button type="button" onClick={onActivate}>Explore in 3D</button>}
                {failed && <span>3D is unavailable on this device. The complete description is shown.</span>}
            </div>
        );
    }
    return <div className={styles.sceneExperience}>
        <div ref={host} className={styles.sceneCanvas} role="img" aria-label={block.alt} />
        <div className={styles.sceneControls}>
            <div aria-live="polite">
                <strong>{currentStep?.title || 'Explore the scene'}</strong>
                <span>{selected ? `Selected: ${selected}` : currentStep?.explanation || 'Drag to orbit, pinch to zoom, or select an object.'}</span>
            </div>
            <div>
                <button type="button" onClick={() => setStep(Math.max(0, step - 1))} disabled={step === 0}>Previous</button>
                <button type="button" onClick={() => setStep(Math.min((block.steps?.length || 1) - 1, step + 1))} disabled={step >= (block.steps?.length || 1) - 1}>Next</button>
                <button type="button" onClick={() => { setSelected(null); setStep(0); setResetKey((value) => value + 1); }}>Reset</button>
            </div>
        </div>
        <div className={styles.sceneObjectList} aria-label="Objects in this model">
            {block.objects.map((item) => <button key={item.id} type="button" aria-pressed={selected === item.label} onClick={() => setSelected(item.label)}>{item.label}</button>)}
        </div>
    </div>;
}
