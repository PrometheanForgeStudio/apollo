import * as THREE from "three"

import { turn } from "./rules.js"

const renderer = new THREE.WebGLRenderer({ antialias: true })
document.body.append(renderer.domElement)

const scene = new THREE.Scene()
scene.background = new THREE.Color(0x202028)
const camera = new THREE.PerspectiveCamera(60, 1, 0.1, 100)
camera.position.z = 3

const box = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshNormalMaterial())
scene.add(box)

function fit() {
  camera.aspect = innerWidth / innerHeight
  camera.updateProjectionMatrix()
  renderer.setSize(innerWidth, innerHeight)
}
addEventListener("resize", fit)
fit()

const clock = new THREE.Timer()
renderer.setAnimationLoop((time) => {
  clock.update(time)
  box.rotation.y = turn(box.rotation.y, clock.getDelta())
  renderer.render(scene, camera)
})
