"""Keyframe helpers: eased keys in seconds, Blender 5 f-curves, looping, and narration timing."""

import json

FPS = 30


def f(t):
    """Seconds to frames."""
    return t * FPS


def load_words(path):
    """Word timestamps written by the voiceover tool (src/transcripts/<slug>.json)."""
    with open(path, encoding="utf8") as fh:
        return json.load(fh)


def word_time(words, text, nth=0):
    """Start time (s) of the nth occurrence of a spoken word, to land motion on the voice."""
    hits = [w for w in words if w["text"].strip().strip(".,:;¿?«»!¡").lower() == text.lower()]
    return hits[nth]["startMs"] / 1000.0


def fcurves(ob):
    """F-curves of an ID (Blender 5 keeps them in the action's channelbag for the ID's slot)."""
    ad = ob.animation_data
    act = ad.action
    if hasattr(act, "fcurves"):
        return act.fcurves
    return act.layers[0].strips[0].channelbag(ad.action_slot).fcurves


def key(ob, path, times_values, index=-1, interp="BEZIER", handles="AUTO_CLAMPED", easing=None):
    """Keyframe ob.<path> at (time_s, value) pairs. value is a number (with index) or a tuple.

    Bezier keys with auto-clamped handles ease in and out of every key and never overshoot, so moves stay
    fluid. Repeat a value at two times to hold it without a dead stop on either side.
    """
    for t, v in times_values:
        if index >= 0:
            getattr(ob, path)[index] = v
        else:
            setattr(ob, path, v)
        ob.keyframe_insert(path, index=index, frame=f(t))
    for fc in fcurves(ob):
        if fc.data_path != path or (index >= 0 and fc.array_index != index):
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = interp
            kp.handle_left_type = handles
            kp.handle_right_type = handles
            if easing:
                kp.easing = easing
        fc.update()


def cycle_linear(ob, path):
    """Make a keyed property loop forever at constant speed (a belt, a turning wheel)."""
    for fc in fcurves(ob):
        if fc.data_path == path:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
            fc.modifiers.new("CYCLES")
