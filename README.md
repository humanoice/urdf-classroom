# Humanoice URDF Classroom

[Open the classroom](https://sitthaveet--urdf-classroom-gateway.us-east.modal.run/)

Use the G2 class password and a browser with WebGL 2. Students need no Docker, ROS or Modal installation.

## First lesson

1. Open **Simple pendulum**. Move the slider and watch the rod rotate around the joint's Y axis. Click **Reset pose**.
2. Change the sphere's radius from `0.1` to `0.2` metres. Wait half a second. Change the axis from `0 1 0` to `1 0 0` and try the slider again.
3. Remove a closing tag. The editor reports the line and pauses the preview on the last valid model. Undo the change to resume.
4. Switch to **RoboParty RPO**. Select `left_knee_joint` and move it. Find its limits in the editor with Ctrl+F or Command+F. Try changing the upper bound from `2.5` to `1.0`.
5. Enable **Collision** and turn off **Visual** to compare the simplified shapes with the rendered parts. The pendulum has no collision shapes.
6. Switch to **PrimeBOT Q1**. Compare its `left_knee_joint` limits with RoboParty's. The wrists and head are fixed, so they have no sliders.

Drag to orbit, right-drag to pan and scroll to zoom. **Reset view** reframes the model. **Reset XML** restores the selected starter. Edits survive model switches and reloads in the same tab. End the session before leaving a shared computer. There are no cloud saves.

The preview shows kinematics. A joint slider sets a position directly. Gravity, mass, actuator dynamics, contacts and ROS topics are outside this lesson.

## Instructor setup

Use Python 3.12 through uv, Node.js 24 with npm, and Chrome for browser tests. Run from this directory.

```sh
make setup
make test
make local  # http://127.0.0.1:8010 with password local
```

In another terminal, run `STUDENTS=1 make smoke URL=http://127.0.0.1:8010` for a local browser check.

```sh
export MODAL_PROFILE=sitthaveet
make deploy
make smoke
```

The separate `urdf-classroom` app uses the existing `g2-classroom` Modal Secret. It reads `CLASSROOM_PASSWORD` when the service starts. Redeploy both classrooms after rotating the shared secret. Keep the password out of source control. The live smoke test reads that variable or the sibling G2 project's ignored `.env.classroom`. It opens ten isolated Chrome contexts, loads all meshes in each, checks editing and joint controls, and saves screenshots to `.cache/`. It uses Modal compute and outbound bandwidth.

## How it works

Modal serves the site, authenticates browsers and validates edited XML. Up to two CPU containers accept 40 concurrent requests each and scale down after inactivity. These settings control request concurrency, not the number of students. Three.js and URDFLoader render locally. The browser reuses parsed meshes across edits.

The [API](API.md) supports [three starters](model/urdf) including Simple pendulum, RoboParty RPO and PrimeBOT Q1. See [model attribution](THIRD_PARTY.md), the [RoboParty license](model/LICENSE) and [Humanoice design system](DESIGN.md). The interface is English-only.
