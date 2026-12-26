"""View the artist's rig with the V12 idle, feathers and palm crystal."""
import argparse
from pathlib import Path
import math
import struct
import sys
import time

import numpy as np
import moderngl as gl

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "render"))
from build import load_rig, shader

# Only the display pass is specific to this viewer. The character and crystal
# share the V12 shader source with the optional Vulkan path.
VERTEX = """#version 430 core
out vec2 uv;
void main(){
    uv=vec2(gl_VertexID==1 ? 2. : 0., gl_VertexID==2 ? 2. : 0.);
    gl_Position=vec4(2.*uv-1.,0.,1.);
}"""
DISPLAY = """#version 430 core
uniform sampler2D hdr;
in vec2 uv;
out vec4 color;
void main() {
    vec2 sz = vec2(textureSize(hdr,0));
    vec2 p = (uv-.5)*vec2(sz.x/sz.y,1.);
    vec4 c = texture(hdr,uv);
    vec3 bg = vec3(.033,.039,.057) + vec3(.073,.088,.124)*exp(-6.*dot(p,p));
    bg += vec3(.061,.044,.025)*exp(-12.*distance(p,vec2(-.19,.21)));
    bg *= 1.-.45*exp(-dot(p*vec2(5.,46.)+vec2(0.,19.6),p*vec2(5.,46.)+vec2(0.,19.6)));
    vec3 x = max(vec3(0.),c.rgb*.165);
    vec3 rgb = pow(clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.),vec3(1./2.2));
    vec3 halo = vec3(0.);
    for (int i=0;i<8;i++) {
        float a = float(i)*.785398;
        vec2 r = vec2(cos(a),sin(a))/sz;
        halo += max(vec3(0.),texture(hdr,uv+3.*r).rgb-1.);
        halo += .42*max(vec3(0.),texture(hdr,uv+8.*r).rgb-1.);
    }
    color=vec4(mix(bg,rgb,clamp(c.a,0.,1.))+.004*halo,1.);
}"""


class Scene:
    def __init__(self, ctx, root):
        self.ctx = ctx
        self.last_size = None
        self.clip = (root / "idle60.bin").read_bytes()
        if len(self.clip) != 720*4100:
            raise ValueError("Run preview/build.py to generate the 720-frame loop.")
        frag = shader("frag", "opengl").replace("float x=.0848-vView.x, y=1.5-vView.y;",
                                                 "float x=-vView.x, y=1.10-vView.y;")
        self.program = ctx.program(vertex_shader=shader("vert", "opengl"), fragment_shader=frag)
        vertices, indices, layers = load_rig(root / "rig")
        self.pose = ctx.buffer(reserve=4096)
        self.textures = ctx.buffer(layers)
        self.vbo, self.ibo = ctx.buffer(vertices), ctx.buffer(indices)
        layout = [(self.vbo, "3f 3f 2f 4u1 4u1 4f1 4f1 4f", "pos", "norm", "uv",
                   "joints", "joints2", "weights", "weights2", "tint")]
        self.mesh = ctx.vertex_array(self.program, layout, self.ibo, index_element_size=4)
        self.gem = ctx.vertex_array(self.program, layout)
        self.post = ctx.vertex_array(ctx.program(vertex_shader=VERTEX, fragment_shader=DISPLAY), [])

    def draw(self, target, seconds, yaw=0., zoom=1., solar=False, size=None):
        ctx = self.ctx
        w, h = size or target.size
        if min(w, h) < 1:
            return
        if (w,h) != self.last_size:
            if self.last_size:
                self.fb.release()
                self.depth.release()
                self.color.release()
            self.color = ctx.texture((w,h), 4, dtype="f2")
            self.color.repeat_x = self.color.repeat_y = False
            self.depth = ctx.depth_renderbuffer((w,h))
            self.fb = ctx.framebuffer([self.color], self.depth)
            self.last_size = (w,h)
        offset = (round(seconds*60) % 720) * 4100
        count, = struct.unpack_from("<I", self.clip, offset)
        pose = np.frombuffer(self.clip, "<f4", 1024, offset+4).copy()
        if count not in (0, 72, 924) or not np.isfinite(pose).all():
            raise ValueError("Invalid pose record")
        # Pivot around the middle of the stance, with the crystal attached.
        c, s = math.cos(yaw), math.sin(yaw)
        pose[16:28] = [c,0,s,.12*(1-c)+.015*s, 0,1,0,0, -s,0,c,.12*s-.015*(1-c)]
        f = 7.35 * zoom * min(1., w/(.62*h))
        pose[:8] = [f*h/w,0,0,-.12*f*h/w, 0,f,0,-f*(1.10+.36*(zoom-1))]
        if solar:
            pose[31] = -1
            count = 0
        self.pose.write(pose)
        self.pose.bind_to_storage_buffer(0)
        self.textures.bind_to_storage_buffer(1)
        self.fb.use()
        self.fb.clear(0.,0.,0.,0.,depth=0.)
        ctx.enable_only(gl.DEPTH_TEST)
        ctx.depth_func = ">"
        self.program["firstInstance"].value = 0
        self.mesh.render()
        if count:
            self.program["firstInstance"].value = 128
            self.gem.render(vertices=count)
        target.use()
        ctx.viewport = (0,0,w,h)
        ctx.disable(gl.DEPTH_TEST)
        self.color.use(0)
        self.post.render(vertices=3)


def check(root, output):
    from PIL import Image
    ctx = gl.create_standalone_context(require=430)
    scene = Scene(ctx, root)
    target = ctx.simple_framebuffer((448,640))
    samples = [(0.,0.,False),(5.,0.,False),(7.5,0.,False),
               (9.5,-.95,False),(2.,math.pi,True),(12.,0.,False)]
    images = []
    for t, angle, solar in samples:
        scene.draw(target,t,angle,1.,solar)
        raw = np.frombuffer(scene.fb.read(components=4,dtype="f4"),np.float32).reshape(640,448,4)
        if ctx.error != "GL_NO_ERROR" or not np.isfinite(raw).all() or (raw[:,:,3]>0).sum()<18000:
            raise RuntimeError(f"Invalid frame at {t} s")
        images.append(Image.frombytes("RGB",target.size,target.read(alignment=1)).transpose(Image.Transpose.FLIP_TOP_BOTTOM))
    if images[0].tobytes()!=images[-1].tobytes() or len({im.tobytes() for im in images})!=5:
        raise RuntimeError("The animation did not change or loop correctly")
    sheet = Image.new("RGB",(448*3,640*2))
    for i, im in enumerate(images):
        sheet.paste(im,((i%3)*448,(i//3)*640))
    with output.open("xb") as stream:
        sheet.save(stream,format="PNG")
    print(ctx.info["GL_RENDERER"], "verified six views and loop continuity", output)


def show(root):
    import pyglet
    from pyglet.window import key
    cfg = pyglet.gl.Config(major_version=4,minor_version=3,double_buffer=True,depth_size=24)
    window = pyglet.window.Window(800,900,caption="Osiris   |   Drag to rotate    Wheel to zoom    Space to pause    S for Solar    R to reset",
                                  config=cfg,resizable=True,vsync=True)
    ctx = gl.create_context(require=430)
    scene = Scene(ctx,root)
    target = ctx.detect_framebuffer(0)
    yaw, zoom, elapsed = 0., 1., 0.
    paused = solar = False
    last = time.perf_counter()

    @window.event
    def on_draw():
        nonlocal last, elapsed
        now = time.perf_counter()
        if not paused:
            elapsed = (elapsed + now-last) % 12.
        last = now
        size = window.get_framebuffer_size()
        if min(size)<1:
            return
        scene.draw(target, elapsed, yaw, zoom, solar, size=size)

    @window.event
    def on_key_press(symbol, modifiers):
        nonlocal paused, solar, yaw, zoom, elapsed
        if symbol == key.SPACE:
            paused = not paused
        elif symbol == key.S:
            solar = not solar
        elif symbol == key.R:
            yaw, zoom, elapsed, solar, paused = 0., 1., 0., False, False

    @window.event
    def on_mouse_drag(x,y,dx,dy,buttons,modifiers):
        nonlocal yaw
        yaw = (yaw+dx*.009) % math.tau

    @window.event
    def on_mouse_scroll(x,y,scroll_x,scroll_y):
        nonlocal zoom
        zoom = min(2.5,max(.65,zoom*1.12**scroll_y))

    pyglet.app.run(interval=1/60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Output directory from preview/build.py")
    parser.add_argument("--check", type=Path, help="Test offscreen and save a new PNG")
    options = parser.parse_args()
    if options.check:
        check(options.root, options.check)
    else:
        show(options.root)
