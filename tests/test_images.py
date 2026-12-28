from app.ai import compositor, image_generator
from app.platforms.specs import PLATFORM_SPECS


def test_procedural_is_deterministic():
    p = image_generator.ProceduralProvider()
    assert p.generate("x").tobytes() == p.generate("x").tobytes()


def test_render_sizes():
    base = image_generator.ProceduralProvider().generate("demo")
    for name, spec in PLATFORM_SPECS.items():
        assert compositor.render(base, "A fairly long headline that must wrap across several lines", name).size == spec.image_size
