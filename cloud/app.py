"""Deploy using make deploy from the project root."""

import modal

app = modal.App("urdf-classroom")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("fastapi==0.168.3", "itsdangerous==2.2.0", "lxml==6.2.1")
    .add_local_dir("model", "/root/model", copy=True)
    .add_local_dir(".cache/br", "/root/.cache/br", copy=True)
    .add_local_dir("web", "/root/web", copy=True)
    .add_local_file(
        "public/logo/logo_white_bg.jpg",
        "/root/public/logo/logo_white_bg.jpg",
        copy=True,
    )
    .add_local_dir(
        "classroom", "/root/classroom", copy=True, ignore=["**/__pycache__/**"]
    )
)


@app.function(
    image=image,
    cpu=1,
    memory=1024,
    max_containers=2,
    scaledown_window=120,
    secrets=[modal.Secret.from_name("g2-classroom")],
)
@modal.concurrent(max_inputs=40)
@modal.asgi_app()
def gateway():
    import os

    from classroom.api import create_app

    return create_app(os.environ["CLASSROOM_PASSWORD"])
