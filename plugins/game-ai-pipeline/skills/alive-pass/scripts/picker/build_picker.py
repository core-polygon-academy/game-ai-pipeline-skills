#!/usr/bin/env python3
"""Concept picker page for an alive-pass gate (stage 4 picks, or any image gate).

    python3 build_picker.py <picker.json> [--out <dir>]

picker.json (paths relative to the json file):
  {"title": "Zone 09 · round 4 type concepts", "storage_key": "z09-r4-picks",
   "intro": "optional html paragraph", "feedback_name": "r4-feedback.md",
   "questions": [{"id": "ceiling", "text": "a rule for every view?", "options": ["a", "b"]}],   (optional, radio)
   "areas": [{"id": "t01_food", "group": "Street-level rooms", "name": "Food counter: Pak Bung",
              "frame": "what the view shows / which rooms follow it", "shot": "base/t01_food.png",
              "concepts": [{"key": "t01_food_1", "title": "lean", "pitch": "one line", "img": "target/t01_food_1.png",
                            "flag": "drift: camera moved" | null, "rec": true | false}]}]}

Writes <out>/index.html (default: beside the json) and <out>/web/*.jpg (1600 px, q86, rebuilt when the source is newer).
The page works from file://: tick concepts (several per area = hybrid), note per image / per area / general, "another
round" per area, choices kept in localStorage, Export feedback -> markdown to paste back into Claude Code.
Each view is a carousel (demo shot, then every concept shown whole); arrows / thumbnails step, Space flips concept <-> demo,
O overlays the demo at 50 % (drift check).
"""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    spec_path = os.path.abspath(args[0])
    base = os.path.dirname(spec_path)
    out = os.path.abspath(args[args.index('--out') + 1]) if '--out' in args else base
    web = os.path.join(out, 'web')
    os.makedirs(web, exist_ok=True)
    spec = json.load(open(spec_path, encoding="utf-8"))

    def jpg(src, name):
        src = os.path.join(base, src)
        dst = os.path.join(web, name + '.jpg')
        if os.path.exists(src) and (not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src)):
            subprocess.run(['magick', src, '-resize', '1600x>', '-quality', '86', dst], check=True)
        return os.path.exists(dst)

    areas, n_img = [], 0
    for a in spec['areas']:
        shot_ok = jpg(a['shot'], 'shot_' + a['id']) if a.get('shot') else False
        cs = []
        for c in a['concepts']:
            ok = jpg(c['img'], c['key'])
            n_img += ok
            cs.append({'key': c['key'], 'title': c.get('title', c['key']), 'pitch': c.get('pitch', ''),
                       'flag': c.get('flag'), 'rec': bool(c.get('rec')), 'ok': ok})
        areas.append({'id': a['id'], 'group': a.get('group', ''), 'name': a.get('name', a['id']),
                      'frame': a.get('frame', ''), 'shot': shot_ok, 'concepts': cs})
    data = {'title': spec.get('title', 'Concept picks'), 'key': spec.get('storage_key', 'alive-picks'),
            'intro': spec.get('intro', ''), 'fname': spec.get('feedback_name', 'concept-feedback.md'),
            'questions': spec.get('questions', []), 'areas': areas}
    tpl = open(os.path.join(HERE, 'picker.template.html'), encoding="utf-8").read()
    page = tpl.replace('/*DATA*/null', json.dumps(data, ensure_ascii=False).replace('</', '<\\/'))
    page = page.replace('<!--TITLE-->', data['title'])
    open(os.path.join(out, 'index.html'), 'w', encoding="utf-8").write(page)
    print(os.path.join(out, 'index.html'), f'{len(areas)} areas, {n_img} images')


if __name__ == '__main__':
    main()
