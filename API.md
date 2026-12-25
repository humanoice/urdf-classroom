# URDF classroom API

Use same-origin HTTPS. Login sets an HTTP-only, Secure, SameSite=Strict cookie for 12 hours. The session identifier in JSON distinguishes browser drafts. Requests authenticate with the cookie.

| Request | Result |
|---|---|
| `GET /session` | `{"session":null}` or the signed-in session identifier |
| `POST /start` | Send JSON `{"password":"…"}`. Returns `{"session":"…"}`. Wrong passwords return 401. A container throttles each IP after 20 failures in ten minutes with 429. |
| `POST /stop` | Clears the browser cookie and returns `{"session":null}`. The UI clears its tab drafts. |
| `GET /api/models` | Model IDs mapped to display names |
| `GET /api/models/{id}` | Starter `{"xml":"…"}` for `pendulum`, `rpo` or `q1` |
| `POST /api/validate` | Send raw UTF-8 XML as `application/xml`. Returns `{"xml":"…"}` for the renderer. Invalid input returns 422 with `{"line":3,"error":"…"}`. Lines start at one. |
| `GET /meshes/{filename}` | A supplied binary STL, privately cacheable for one day |
| `GET /model/LICENSE` | RoboParty model license |

Model, validation, license and mesh routes require login. Missing authentication returns 401 and unknown models or meshes return 404. Invalid UTF-8 returns 400. XML larger than 128 KiB returns 413. Keep the student's original text in the editor because validation strips comments and normalizes numeric spacing.

## Supported URDF

The [classroom grammar](classroom/urdf.dtd) covers the supplied models. Use one connected tree of up to 128 links and 256 shapes. Supported geometry includes boxes, spheres, cylinders and the supplied `../meshes/*.STL` paths. Colors are RGBA values from 0 to 1. References to external files, textures, custom document types and xacro are disabled.

Fixed joints have no slider. Revolute and prismatic joints require ordered lower and upper limits. Angles are radians and distances are metres. Continuous joints use one full turn on the slider, from −π to π. The preview preserves joint positions through valid edits and clamps them to changed limits.
