# Third-party models

## RoboParty RPO

Model: https://github.com/Roboparty/rpo_description
Revision: 37aac9ca665e92731444a1618320078e7ba21569
Included source: model/urdf/rpo.urdf and the 24 STL files it references, unchanged.
License: CERN-OHL-W-2.0, full text at model/LICENSE.
The browser resolves relative mesh paths in memory only.
Teaching code is independent of the RoboParty inference runtime.
No trained policy, hardware driver, firmware or inference model is included.

## PrimeBOT Q1

[QyroTech/qyro-q1-urdf](https://github.com/QyroTech/qyro-q1-urdf/tree/88853553312577e071c3905a8a65ae22b2c3e8ee) supplies `urdf/q1_v3.urdf` and 24 STL meshes.
The classroom copy at `model/urdf/q1.urdf` omits the MuJoCo compiler block, the `dont_collapse` attributes and the fixed head joint's zero axis.
The mesh files and references use a `q1_` prefix to avoid filename conflicts with RoboParty. The STL contents are unchanged.

The upstream [package.xml](https://github.com/QyroTech/qyro-q1-urdf/blob/88853553312577e071c3905a8a65ae22b2c3e8ee/package.xml) declares BSD without specifying a variant or providing license text.
