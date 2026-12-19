import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { STLLoader } from "three/addons/loaders/STLLoader.js";
import URDFLoader from "urdf-loader";

const $ = (id) => document.getElementById(id);
const geometries = new Map();
const stl = new STLLoader();

// Share one parsed geometry across visuals, collisions and subsequent edits.
async function preload(path) {
  if (!geometries.has(path)) {
    const load = async () => {
      const response = await fetch(path.slice(2));
      if (!response.ok)
        throw new Error("Mesh failed to load. Check your session.");
      const geometry = stl.parse(await response.arrayBuffer());
      geometry.userData.shared = true;
      return geometry;
    };
    geometries.set(
      path,
      load().catch((error) => {
        geometries.delete(path);
        throw error;
      }),
    );
  }
  return [path, await geometries.get(path)];
}

export function createViewer() {
  const canvas = $("view");
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x241922);
  const camera = new THREE.PerspectiveCamera(38, 1, 0.001, 200);
  camera.up.set(0, 0, 1);
  camera.position.set(2, -3, 1);
  const controls = new OrbitControls(camera, canvas);
  const render = () => renderer.render(scene, camera);
  controls.addEventListener("change", render);
  const light = new THREE.DirectionalLight(0xfff6e8, 2.1);
  light.position.set(4, -4, 7);
  const fill = new THREE.DirectionalLight(0xffebf3, 1.2);
  fill.position.set(-2, 3, 2);
  const grid = new THREE.GridHelper(8, 40, 0x997b89, 0x503e4a);
  grid.rotation.x = Math.PI / 2;
  const axes = new THREE.AxesHelper(0.24);
  scene.add(
    light,
    fill,
    new THREE.HemisphereLight(0xffffff, 0xb198a5, 1.3),
    grid,
    axes,
  );

  let robot;
  let model;
  let joints = [];
  const joint = $("joint");
  const angle = $("angle");

  let manualCamera = false;
  controls.addEventListener("start", () => {
    manualCamera = true;
  });

  function fit() {
    manualCamera = false;
    if (!robot) return;
    const box = new THREE.Box3().setFromObject(robot);
    if (box.isEmpty()) return;
    box.getCenter(controls.target);
    const size = box.getSize(new THREE.Vector3());
    const span = Math.max(
      size.z,
      Math.max(size.x, size.y) / camera.aspect,
      0.1,
    );
    const distance = span * 1.95;
    camera.near = distance / 1000;
    camera.far = Math.max(100, distance * 100);
    camera.updateProjectionMatrix();
    camera.position
      .set(...(model === "pendulum" ? [0.34, -1, 0.26] : [1, -0.68, 0.38]))
      .setLength(distance)
      .add(controls.target);
    controls.update();
    render();
  }
  new ResizeObserver(() => {
    const { clientWidth: w, clientHeight: h } = canvas;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    render();
  }).observe(canvas);

  function visibility() {
    robot?.traverse((node) => {
      if (node.isURDFVisual) node.visible = $("visual").checked;
      if (node.isURDFCollider) node.visible = $("collision").checked;
    });
    render();
  }
  $("visual").onchange = $("collision").onchange = visibility;
  $("camera").onclick = fit;

  function displayJoint() {
    const current = robot?.joints[joint.value];
    angle.disabled = joint.disabled = $("center").disabled = !current;
    if (!current) {
      $("rad").textContent = "—";
      return;
    }
    const continuous = current.jointType === "continuous";
    angle.min = continuous ? -Math.PI : current.limit.lower;
    angle.max = continuous ? Math.PI : current.limit.upper;
    angle.value = current.angle;
    const unit = current.jointType === "prismatic" ? "m" : "rad";
    $("rad").textContent = current.angle.toFixed(2) + " " + unit;
  }
  function pose(previous) {
    for (const j of joints) {
      const value = previous?.joints[j.name]?.angle ?? 0;
      j.setJointValue(
        j.jointType === "continuous"
          ? value
          : THREE.MathUtils.clamp(value, j.limit.lower, j.limit.upper),
      );
    }
    displayJoint();
    render();
  }
  joint.onchange = displayJoint;
  angle.oninput = () => {
    robot.setJointValue(joint.value, angle.valueAsNumber);
    displayJoint();
    if (!manualCamera && model === "pendulum") fit();
    else render();
  };
  $("center").onclick = () => {
    pose();
    if (!manualCamera) fit();
  };
  displayJoint();

  function clear() {
    if (!robot) return;
    scene.remove(robot);
    robot.traverse((item) => {
      if (!item.isMesh) return;
      if (!item.geometry.userData.shared) item.geometry.dispose();
      item.material.dispose();
    });
    robot = null;
    joints = [];
    joint.replaceChildren();
    displayJoint();
    render();
  }

  async function update(xml, id, isCurrent, progress) {
    const document = new DOMParser().parseFromString(xml, "application/xml");
    const paths = new Set(
      Array.from(document.querySelectorAll("mesh"), (n) =>
        n.getAttribute("filename"),
      ),
    );
    let count = 0;
    const loaded = new Map(
      await Promise.all(
        [...paths].map(async (path) => {
          const data = await preload(path);
          if (isCurrent()) progress(++count, paths.size);
          return data;
        }),
      ),
    );
    if (!isCurrent()) return;
    const loader = new URDFLoader();
    loader.parseCollision = true;
    loader.loadMeshCb = (path, manager, material, done) => {
      done(new THREE.Mesh(loaded.get(path), material));
    };
    const next = loader.parse(document);
    next.traverse((node) => {
      if (node.isURDFCollider) {
        node.traverse((part) => {
          if (part.isMesh) {
            part.material.color.set(0xfae251);
            part.material.transparent = true;
            part.material.opacity = 0.58;
            part.material.depthWrite = false;
            part.material.polygonOffset = true;
            part.material.polygonOffsetFactor = -1;
          }
        });
      }
    });
    const previous = id === model ? robot : null;
    const selected = joint.value;
    clear();
    robot = next;
    model = id;
    scene.add(robot);
    joints = Object.values(robot.joints).filter((j) => j.jointType !== "fixed");
    for (const j of joints) joint.add(new Option(j.name, j.name));
    if (!joints.length) joint.add(new Option("No movable joints", ""));
    if (previous && joints.some((j) => j.name === selected))
      joint.value = selected;
    const bounds = new THREE.Box3().setFromObject(robot);
    grid.position.z = bounds.isEmpty() ? 0 : bounds.min.z - 0.005;
    pose(previous);
    const hasCollision = !!document.querySelector("collision");
    $("collision").disabled = !hasCollision;
    if (!previous || !hasCollision) {
      $("visual").checked = true;
      $("collision").checked = false;
    }
    visibility();
    if (!previous || !manualCamera) fit();
  }

  return { update, clear };
}
