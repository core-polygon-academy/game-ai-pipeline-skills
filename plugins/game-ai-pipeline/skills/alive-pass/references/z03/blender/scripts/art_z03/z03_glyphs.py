"""Hall glyph strokes shared by tex_gen.py (hanging-sign faces, T-012) and z03_alive_signs.py (floor stencils).
Plain Python, no imports: usable inside Blender and from the texture scripts."""

# stroke glyphs in a unit box (x right, y up), polylines; drawn with a forward slant like the counter fascia glyphs
GLYPHS = {
    "LAM": [[(0.05, 0.0), (0.45, 1.0), (0.95, 0.0)]],
    "ALPHA": [[(0.05, 0.0), (0.5, 1.0), (0.95, 0.0)], [(0.3, 0.38), (0.7, 0.38)]],
    "TAU": [[(0.0, 1.0), (1.0, 1.0)], [(0.62, 1.0), (0.32, 0.0)]],
    "GAM": [[(0.2, 0.0), (0.2, 1.0), (0.95, 1.0)]],
    "PI": [[(0.12, 0.0), (0.12, 1.0), (0.88, 1.0), (0.88, 0.0)]],
    "PERP": [[(0.5, 1.0), (0.5, 0.0)], [(0.05, 0.0), (0.95, 0.0)]],
    "XI": [[(0.05, 1.0), (0.95, 1.0)], [(0.2, 0.5), (0.8, 0.5)], [(0.05, 0.0), (0.95, 0.0)]],
    "SL": [[(0.1, 0.0), (0.9, 1.0)]],
    "DIA": [[(0.5, 1.0), (0.95, 0.5), (0.5, 0.0), (0.05, 0.5), (0.5, 1.0)], [(0.3, 0.25), (0.7, 0.75)]],
}
