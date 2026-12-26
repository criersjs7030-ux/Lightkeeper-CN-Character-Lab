"""Run with python -I -B test_render.py. No GPU or model required."""
import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest


spec = importlib.util.spec_from_file_location("h113_render", Path(__file__).with_name("build.py"))
render = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render)


class ShaderTests(unittest.TestCase):
    def test_common_code(self):
        for api in ("opengl", "vulkan"):
            vertex = render.shader("vert", api)
            fragment = render.shader("frag", api)
            self.assertNotIn("#include", vertex + fragment)
            self.assertEqual(vertex.count("void main("), 1)
            self.assertEqual(fragment.count("void main("), 1)
            self.assertIn("void featherMotion(", vertex)
            self.assertIn("void drawGem(", vertex)
            self.assertIn("void shadeGem(", fragment)
            self.assertIn("crystalReflection(N,V)", fragment)

    def test_gl_clip_and_instance(self):
        gl = render.shader("vert", "opengl")
        self.assertNotIn("gl_VertexIndex", gl)
        self.assertNotIn("gl_InstanceIndex", gl)
        self.assertIn("gl_InstanceID + firstInstance", gl)
        self.assertIn("2.0 * gl_Position.z - gl_Position.w", gl)
        self.assertNotIn("firstInstance", render.shader("vert"))


class MeshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, nv, ni, _ = render.EXPECTED
        vertex = render.VERTEX.pack(0, 0, 0, 0, 0, 1, 0, 0, *([0]*8),
                                    255, *([0]*7), 1, 1, 1, 0)
        cls.mesh = render.HEADER.pack(*render.EXPECTED) + vertex * nv + bytes(4 * ni)

    def test_mesh(self):
        vertices, indices = render._mesh(self.mesh)
        self.assertEqual(len(vertices), 24277 * 64)
        self.assertEqual(len(indices), 113319 * 4)

    def test_reject_bad_attribute_or_index(self):
        for offset, invalid in ((0, b"\0"), (16, struct.pack("<f", float("nan"))),
                                (16 + 32, b"\x44"), (16 + 40, b"\x01"),
                                (len(self.mesh) - 4, struct.pack("<I", 24277))):
            data = bytearray(self.mesh)
            data[offset:offset + len(invalid)] = invalid
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                render._mesh(data)

    def test_reject_short_texture(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "actor.dat").write_bytes(self.mesh)
            (path / "atlas.rgba").write_bytes(b"\0")
            with self.assertRaisesRegex(ValueError, "atlas.rgba"):
                render.load_rig(path)


if __name__ == "__main__":
    unittest.main()
