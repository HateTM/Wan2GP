# Transpiled from the original H3 Scene Studio standalone engine.
# Keep JS semantics intact; do not hand-edit prompt logic here.
from .runtime import *  # noqa: F401,F403

PRESET = _obj({"fm": _arr([_arr(["the female", "she", 0, 1, 1]), _arr(["the man", "he", 1, 0, 0])]), "ff": _arr([_arr(["female 1", "she", 0, 1, 1]), _arr(["female 2", "she", 0, 1, 1])]), "mm": _arr([_arr(["the first man", "he", 1, 0, 0]), _arr(["the second man", "he", 1, 0, 0])]), "fmm": _arr([_arr(["the female", "she", 0, 1, 1]), _arr(["the first man", "he", 1, 0, 0]), _arr(["the second man", "he", 1, 0, 0])]), "ffm": _arr([_arr(["female 1", "she", 0, 1, 1]), _arr(["female 2", "she", 0, 1, 1]), _arr(["the man", "he", 1, 0, 0])]), "fff": _arr([_arr(["female 1", "she", 0, 1, 1]), _arr(["female 2", "she", 0, 1, 1]), _arr(["female 3", "she", 0, 1, 1])]), "mmm": _arr([_arr(["the first man", "he", 1, 0, 0]), _arr(["the second man", "he", 1, 0, 0]), _arr(["the third man", "he", 1, 0, 0])]), "ffmm": _arr([_arr(["female 1", "she", 0, 1, 1]), _arr(["female 2", "she", 0, 1, 1]), _arr(["the first man", "he", 1, 0, 0]), _arr(["the second man", "he", 1, 0, 0])]), "soloF": _arr([_arr(["the female", "she", 0, 1, 1])]), "soloM": _arr([_arr(["the man", "he", 1, 0, 0])])})

POS = _obj({"missionary": _arr(["missionary, receiver on their back, giver between the legs", "missionary, knees pulled to chest", "missionary, one leg over the giver's shoulder", "ankles on shoulders", "mating press, receiver folded, giver's weight on them", "missionary, legs wrapped around the waist"]), "doggy": _arr(["doggy, hands and knees, back arched", "face-down ass-up, chest to the surface", "lazy doggy on elbows, face turned to camera", "prone bone, flat on the stomach", "doggy, cheek on the surface, looking back", "both upright on knees, giver flush to the back"]), "cowgirl": _arr(["cowgirl, facing the giver, sitting on them", "reverse cowgirl, ass toward the giver's face", "cowgirl lean-forward, breasts in the face", "squatting ride, feet planted", "rider laid back against the giver's thighs, being bounced"]), "standing": _arr(["standing doggy, bent at the waist", "standing face to face, one thigh hiked", "lifted, legs around the waist", "standing, chest to the plane of the frame, giver behind", "standing split, one foot up"]), "side": _arr(["spooning, giver behind", "facing side-lying, top leg over the hip", "scissor side-lying, legs tangled", "sideways doggy, torso twisted so the face reads"]), "seated": _arr(["in the lap, facing, full-sink", "in the lap facing away", "straddling one thigh and grinding", "on the edge, giver between the knees"]), "oralpos": _arr(["kneeling between the feet, mouth working", "sitting on the edge, giver on the surface", "69 stack", "facesitting, thighs either side of the head", "receiver on their back, giver between the thighs to eat", "standing oral, one upright, one kneeling", "side-lying, head in the lap", "feeding a cock down into a mouth on its back"]), "folded": _arr(["legs-up press, knees by the ears", "happy baby, holding their own thighs open", "folded missionary, pelvis tilted up", "knees to chest, deep angle"]), "breastpos": _arr(["giver straddling the ribs for a titfuck", "kneeling titfuck, breasts pushed around the shaft", "from behind, hands on the breasts while fucking", "face in the breasts while the hips keep moving", "side-lying, working between the breasts"]), "grouppos": _arr(["spit-roast line: one at the mouth, one at the hips", "on their back, one at the head, one between the legs", "sandwich: one under, one over, receiver in the middle", "two mouths on one cock or one pussy", "one riding the cock, one sitting on the face", "side-by-side receivers, giver moving between them", "train: three bodies stacked kneeling"]), "solo": _arr(["standing in front of a mirror, body to camera", "phone selfie hold, arm out, face and chest in frame", "standing full-body, weight on one hip", "on the edge of a surface, knees together then open", "kneeling on the surface facing camera", "bent forward, ass to camera, looking back", "lying on her back on the surface, knees up, showing herself"])})

DIST_NAME = _obj({"macro": "a very tight detail shot, only a few inches of skin in frame", "ecu": "an extreme close-up, one face or one pair of hands filling the frame", "cu": "a close-up, face and upper chest readable", "mcu": "a medium close-up, heads and torsos in frame", "ms": "a medium shot, bodies from about the thighs up", "loose": "a wider shot of the full bodies, keep the same backdrop"})

DIST = _obj({"macro": _arr(["very tight detail on skin or fabric", "very tight detail on an eye or a mouth", "very tight detail on a hand", "very tight detail on hair against a shoulder"]), "ecu": _arr(["extreme close-up of a face", "extreme close-up of hands", "extreme close-up of the two torsos meeting", "extreme close-up of eyes"]), "cu": _arr(["close-up of a face", "close-up profile of two bodies", "close-up from behind on the back and hips", "close-up on a mouth"]), "mcu": _arr(["medium close-up, faces and torsos together", "medium close-up over a shoulder", "medium close-up from the ribs to the hips", "medium close-up two-shot, eye contact"]), "ms": _arr(["medium shot, both bodies readable from the thighs up", "medium side shot of both bodies", "medium shot from behind", "medium three-quarter, hands and hips in"]), "loose": _arr(["wider two-body or three-body frame", "knees-to-head, bodies only, same backdrop", "wide enough for the group, still on the people", "full standing or kneeling bodies"])})

ANGLE = _arr(["eye-level on the faces", "eye-level on the nearer face", "slightly high looking down the torso", "high from above the chests", "almost top-down on the laps", "straight down from above", "slightly low looking up the torso", "low from below", "from below between the ankles looking up", "true side profile at 90 degrees", "high profile looking down the face", "low profile looking up the chin", "three-quarter front", "three-quarter rear", "over the shoulder of the first body", "over the shoulder of the second body", "from the far hip across the lap", "between the two bodies", "from below looking up", "a slight 8 degree tilt", "straight into the face", "worm's-eye between the feet", "bird's-eye looking straight down the backs", "hip-height true side", "through the gap of the thighs", "peeking past a shoulder into the act"])

POV = _arr(["first-person looking down the body", "first-person looking at the other face", "eye-level first-person", "low first-person from the chest", "over-the-shoulder first-person", "first-person looking down at the join"])

MOVE = _arr([_obj({"t": "locked-off static, only bodies move", "lock": 1}), _obj({"t": "locked with micro-sway", "lock": 1}), _obj({"t": "very slow push-in toward the faces", "lock": 0}), _obj({"t": "slow push-in from a medium close-up into an extreme close-up", "lock": 0}), _obj({"t": "slow pull-out that reveals more body, keep the same backdrop", "lock": 0}), _obj({"t": "slow 20° arc around the hips", "lock": 0}), _obj({"t": "slow 30° orbit, distance locked", "lock": 0}), _obj({"t": "tilt up from the torso to the face, hold", "lock": 0}), _obj({"t": "tilt down from eyes onto the chest", "lock": 0}), _obj({"t": "slow truck a few inches, horizon level", "lock": 0}), _obj({"t": "rack focus hands → eyes", "lock": 0}), _obj({"t": "rack focus face → torso", "lock": 0}), _obj({"t": "boom down the spine", "lock": 0}), _obj({"t": "boom up from the torso to the face", "lock": 0}), _obj({"t": "vertical follow along the bodies, small travel", "lock": 0}), _obj({"t": "controlled handheld, no whip", "lock": 0}), _obj({"t": "dirty handheld, slight shake", "lock": 0}), _obj({"t": "static first beat, tiny late push", "lock": 0}), _obj({"t": "slow creep from over a shoulder into a side profile", "lock": 0}), _obj({"t": "push past a hip into the two bodies", "lock": 0}), _obj({"t": "slow pan across the two bodies, horizon level", "lock": 0}), _obj({"t": "rise along the body from hips to face", "lock": 0}), _obj({"t": "drop along the body from face to hips", "lock": 0}), _obj({"t": "creep in a few inches, no cut", "lock": 0}), _obj({"t": "peek out from behind a shoulder into the act", "lock": 0}), _obj({"t": "short orbit around the hips, stay close", "lock": 0})])

ACTS = _arr([_obj({"id": "bj", "fam": _arr(["oral", "mixed"]), "pos": "oralpos", "min": 2, "need": (lambda s: hasP(s)), "title": "blowjob", "doer": "mouth on cock", "start": _obj({"soft": _arr(["cock on the lower lip"]), "mid": _arr(["mouth already sealed on the head"]), "hard": _arr(["already sloppy on it"]), "raw": _arr(["already buried in the throat"])}), "act": _obj({"soft": _arr(["long wet licks, tip-only suck"]), "mid": _arr(["steady half-shaft bob, hand on the base"]), "hard": _arr(["sloppy fast bob, deep every other stroke"]), "raw": _arr(["throat on purpose, choke and stay"])})}), _obj({"id": "cunn", "fam": _arr(["oral", "mixed"]), "pos": "oralpos", "min": 2, "need": (lambda s: hasV(s)), "title": "cunnilingus", "doer": "mouth on pussy", "start": _obj({"soft": _arr(["breath on the pussy, not touching"]), "mid": _arr(["tongue already on the clit"]), "hard": _arr(["face already buried"]), "raw": _arr(["mouth open on it, messy"])}), "act": _obj({"soft": _arr(["flat long licks"]), "mid": _arr(["pointed tongue on the clit, two fingers low"]), "hard": _arr(["face grinding, sucking"]), "raw": _arr(["eating it sloppy, thighs on the ears"])})}), _obj({"id": "rim", "fam": _arr(["oral"]), "pos": "doggy", "min": 2, "need": (lambda : True), "title": "rimming", "doer": "mouth on ass", "start": _obj({"soft": _arr(["hands spreading the ass"]), "mid": _arr(["tongue already on the hole"]), "hard": _arr(["face in, spit on the ass"]), "raw": _arr(["tongue buried"])}), "act": _obj({"soft": _arr(["slow circles on the rim"]), "mid": _arr(["tongue in the hole, hand working in front"]), "hard": _arr(["wet and hungry"]), "raw": _arr(["using the hole with the tongue like they will fuck it next"])})}), _obj({"id": "hj", "fam": _arr(["hands", "mixed"]), "pos": "seated", "min": 2, "need": (lambda s: hasP(s)), "title": "handjob", "doer": "hand on cock", "start": _obj({"soft": _arr(["fist resting on the shaft"]), "mid": _arr(["already stroking wet"]), "hard": _arr(["fast wet stroke"]), "raw": _arr(["two-handed, aiming it at a mouth or breasts"])}), "act": _obj({"soft": _arr(["slow twist, thumb on the ridge"]), "mid": _arr(["even stroke, other hand on the balls"]), "hard": _arr(["fast and tight"]), "raw": _arr(["jerking it to spill now"])})}), _obj({"id": "finger", "fam": _arr(["hands", "mixed"]), "pos": "missionary", "min": 1, "need": (lambda s: hasV(s)), "title": "fingering", "doer": "fingers in pussy", "start": _obj({"soft": _arr(["fingers on the slit"]), "mid": _arr(["already inside, slow curl"]), "hard": _arr(["finger-fucking, wet"]), "raw": _arr(["three fingers, palm slapping the clit"])}), "act": _obj({"soft": _arr(["slow in-out, thumb on clit"]), "mid": _arr(["come-hither curl"]), "hard": _arr(["hard wrist"]), "raw": _arr(["hand used like a cock"])})}), _obj({"id": "trib", "fam": _arr(["hands", "vaginal"]), "pos": "side", "min": 2, "need": (lambda s: ((countV(s)) >= (2))), "title": "tribbing", "doer": "pussy on pussy or thigh", "start": _obj({"soft": _arr(["cunts stacked, still"]), "mid": _arr(["already grinding"]), "hard": _arr(["wet grind, hips snapping"]), "raw": _arr(["riding the other pussy hard"])}), "act": _obj({"soft": _arr(["slow circular grind"]), "mid": _arr(["steady scissor"]), "hard": _arr(["wet slap"]), "raw": _arr(["grind to wreck"])})}), _obj({"id": "titfuck", "fam": _arr(["breast"]), "pos": "breastpos", "min": 2, "need": (lambda s: ((hasB(s)) and (hasP(s)))), "title": "titfuck", "doer": "cock between breasts", "start": _obj({"soft": _arr(["cock laid in the cleavage"]), "mid": _arr(["already sliding through"]), "hard": _arr(["spit-slick cleavage, thrusting"]), "raw": _arr(["fucking the tits, head popping toward a tongue"])}), "act": _obj({"soft": _arr(["slow slide"]), "mid": _arr(["even thrust, spit for slick"]), "hard": _arr(["fast, head punching out of cleavage"]), "raw": _arr(["tits used like a hole, mouth catching the outstroke"])})}), _obj({"id": "breastplay", "fam": _arr(["breast"]), "pos": "breastpos", "min": 1, "need": (lambda s: hasB(s)), "title": "breast worship", "doer": "mouth and hands on breasts", "start": _obj({"soft": _arr(["mouth near a nipple"]), "mid": _arr(["already sucking a nipple"]), "hard": _arr(["face mashed in the breasts"]), "raw": _arr(["using the breasts hard"])}), "act": _obj({"soft": _arr(["lick and kiss"]), "mid": _arr(["suck one, pinch the other"]), "hard": _arr(["motorboat, bounce"]), "raw": _arr(["rough grip on the breasts while hips slam"])})}), _obj({"id": "piv", "fam": _arr(["vaginal", "mixed"]), "pos": "missionary", "min": 2, "need": (lambda s: ((hasV(s)) and (((hasP(s)) or (T()))))), "title": "vaginal sex", "doer": "cock or strap in pussy", "start": _obj({"soft": _arr(["head notched in the slit"]), "mid": _arr(["already inside, slow grind"]), "hard": _arr(["already bottoming out"]), "raw": _arr(["buried to the base, hips snapping"])}), "act": _obj({"soft": _arr(["slow deep strokes, staying in"]), "mid": _arr(["full-length in-and-out"]), "hard": _arr(["hard fuck, hips slapping"]), "raw": _arr(["pounding, no pretty pause"])})}), _obj({"id": "anal", "fam": _arr(["anal", "mixed"]), "pos": "doggy", "min": 2, "need": (lambda s: ((hasP(s)) or (T()))), "title": "anal", "doer": "cock or strap in ass", "start": _obj({"soft": _arr(["head pressing on the hole"]), "mid": _arr(["already in, slow"]), "hard": _arr(["seated deep in the ass"]), "raw": _arr(["ass full, hips slapping"])}), "act": _obj({"soft": _arr(["tiny strokes, staying deep"]), "mid": _arr(["steady ass-fuck"]), "hard": _arr(["hard thrusts, hole gripping the pull-out"]), "raw": _arr(["using the ass, deep and mean"])})}), _obj({"id": "soloM", "fam": _arr(["hands"]), "pos": "seated", "min": 1, "max": 1, "need": (lambda s: ((_eq(_len(s), 1)) and (_get(_get(s, 0), "p")))), "title": "solo male", "doer": "hand on own cock", "start": _obj({"soft": _arr(["cock in hand, still"]), "mid": _arr(["already stroking"]), "hard": _arr(["fast wet stroke"]), "raw": _arr(["fucking his own fist"])}), "act": _obj({"soft": _arr(["slow, watching the head"]), "mid": _arr(["even stroke"]), "hard": _arr(["hips into the fist"]), "raw": _arr(["aiming the head at the lens"])})}), _obj({"id": "soloF", "fam": _arr(["hands", "breast", "solo"]), "pos": "solo", "min": 1, "max": 1, "need": (lambda s: ((_eq(_len(s), 1)) and (_get(_get(s, 0), "v")))), "title": "solo female", "doer": "hands on own body", "start": _obj({"soft": _arr(["hand over the pussy"]), "mid": _arr(["fingers circling the clit"]), "hard": _arr(["already fingering"]), "raw": _arr(["fucking herself with the hand"])}), "act": _obj({"soft": _arr(["slow clit circles"]), "mid": _arr(["two fingers in, palm on clit"]), "hard": _arr(["hard and wet"]), "raw": _arr(["using herself sloppy"])})}), _obj({"id": "mirrorF", "fam": _arr(["solo"]), "pos": "solo", "min": 1, "max": 1, "need": (lambda s: ((_eq(_len(s), 1)) and (_get(_get(s, 0), "v")))), "title": "mirror selfie", "doer": "female 1 films herself in a mirror", "start": _obj({"soft": _arr(["phone up, looking at her own reflection"]), "mid": _arr(["already filming, adjusting the angle"]), "hard": _arr(["phone low, body filling the mirror"]), "raw": _arr(["phone close, showing pussy and tits in the glass"])}), "act": _obj({"soft": _arr(["tilts the phone, checks her face and chest"]), "mid": _arr(["turns in the mirror, shows ass then tits"]), "hard": _arr(["pulls clothes aside for the mirror"]), "raw": _arr(["holds the phone and touches herself while watching the reflection"])})}), _obj({"id": "showcaseF", "fam": _arr(["solo"]), "pos": "solo", "min": 1, "max": 1, "need": (lambda s: ((_eq(_len(s), 1)) and (_get(_get(s, 0), "v")))), "title": "showcasing", "doer": "female 1 presents her body to camera", "start": _obj({"soft": _arr(["stands facing camera, still"]), "mid": _arr(["already turning, showing a side"]), "hard": _arr(["bent or arched, presenting tits and ass"]), "raw": _arr(["spread or bent, showing pussy to camera"])}), "act": _obj({"soft": _arr(["shifts weight, lifts a hand through her hair"]), "mid": _arr(["turns slowly, shows chest, then ass"]), "hard": _arr(["leans in, pushes breasts together, looks at camera"]), "raw": _arr(["spreads herself for camera, no cute posing"])})}), _obj({"id": "undressF", "fam": _arr(["solo"]), "pos": "solo", "min": 1, "max": 1, "need": (lambda s: ((_eq(_len(s), 1)) and (_get(_get(s, 0), "v")))), "title": "undressing", "doer": "female 1 takes clothes off", "start": _obj({"soft": _arr(["fully dressed as the clothing line says, hands on the first garment"]), "mid": _arr(["top already coming off"]), "hard": _arr(["clothes half off, tits out"]), "raw": _arr(["almost naked, last piece coming down"])}), "act": _obj({"soft": _arr(["unbuttons or slides one strap"]), "mid": _arr(["pulls the top off, then the bottoms start down"]), "hard": _arr(["yanks clothes down her thighs"]), "raw": _arr(["strips the last piece and drops it"])})}), _obj({"id": "bendF", "fam": _arr(["solo"]), "pos": "solo", "min": 1, "max": 1, "need": (lambda s: ((_eq(_len(s), 1)) and (_get(_get(s, 0), "v")))), "title": "bend and look back", "doer": "female 1 bends for camera", "start": _obj({"soft": _arr(["standing, starts to fold forward"]), "mid": _arr(["already bent, looking back"]), "hard": _arr(["ass high, looking back at camera"]), "raw": _arr(["bent, reaches back and spreads"])}), "act": _obj({"soft": _arr(["bends a little, looks over her shoulder"]), "mid": _arr(["holds the bend, ass to camera"]), "hard": _arr(["arches harder, looks back"]), "raw": _arr(["stays bent and touches herself"])})}), _obj({"id": "spitroast", "fam": _arr(["group", "mixed", "oral"]), "pos": "grouppos", "min": 3, "need": (lambda s: ((((countP(s)) >= (2))) or (((((countP(s)) >= (1))) and (T()))))), "title": "spit-roast", "doer": "mouth + hole at once", "start": _obj({"soft": _arr(["one cock at the lips, one notched at the hips"]), "mid": _arr(["already taking both ends slow"]), "hard": _arr(["already used at both ends"]), "raw": _arr(["mouth and hole full, both moving"])}), "act": _obj({"soft": _arr(["front lets the mouth work, back grinds"]), "mid": _arr(["shared rhythm"]), "hard": _arr(["both pumping"]), "raw": _arr(["both ends used, middle body taking it"])})}), _obj({"id": "dp", "fam": _arr(["group", "anal", "vaginal"]), "pos": "grouppos", "min": 3, "need": (lambda s: ((hasV(s)) and (((((countP(s)) >= (2))) or (T()))))), "title": "double penetration", "doer": "pussy and ass filled together", "start": _obj({"soft": _arr(["one in the pussy, the other pressing the ass"]), "mid": _arr(["both inside, tiny moves"]), "hard": _arr(["both pumping"]), "raw": _arr(["stuffed, both moving"])}), "act": _obj({"soft": _arr(["alternating tiny strokes"]), "mid": _arr(["same-tempo double fuck"]), "hard": _arr(["hard DP"]), "raw": _arr(["no pause, both holes used"])})}), _obj({"id": "twoOnOneOral", "fam": _arr(["group", "oral"]), "pos": "grouppos", "min": 3, "need": (lambda s: ((hasP(s)) or (hasV(s)))), "title": "two mouths on one", "doer": "two mouths, one body", "start": _obj({"soft": _arr(["two faces close, not sharing yet"]), "mid": _arr(["two tongues already on it"]), "hard": _arr(["fighting for it"]), "raw": _arr(["both mouths sloppy on the same cock or cunt"])}), "act": _obj({"soft": _arr(["taking turns"]), "mid": _arr(["one on shaft or hole, one on head or clit"]), "hard": _arr(["messy share"]), "raw": _arr(["both at once"])})}), _obj({"id": "rideAndSit", "fam": _arr(["group", "mixed"]), "pos": "grouppos", "min": 3, "need": (lambda s: ((((hasP(s)) or (T()))) and (hasV(s)))), "title": "ride + facesit", "doer": "one riding, one sitting on a face", "start": _obj({"soft": _arr(["one hovering the cock, one hovering the mouth"]), "mid": _arr(["already riding and sitting"]), "hard": _arr(["bouncing on both ends"]), "raw": _arr(["using the body under them"])}), "act": _obj({"soft": _arr(["slow sit, slow grind"]), "mid": _arr(["shared bounce"]), "hard": _arr(["face and cock both used"]), "raw": _arr(["smother and ride"])})}), _obj({"id": "watch", "fam": _arr(["group"]), "pos": "grouppos", "min": 3, "need": (lambda : True), "title": "third watches / holds", "doer": "couple plus a close third", "start": _obj({"soft": _arr(["third close, watching"]), "mid": _arr(["third already touching"]), "hard": _arr(["third holding the receiver open"]), "raw": _arr(["third in the hair while the other slams"])}), "act": _obj({"soft": _arr(["watcher strokes a thigh"]), "mid": _arr(["watcher kisses the receiver during"]), "hard": _arr(["watcher feeds a cock or breast into the mouth"]), "raw": _arr(["watcher pins them so they can get wrecked"])})})])

PHASES = _obj({"notch": "PHASE: notched / about to enter or about to take it in the mouth. Almost still. Show the connection before the rhythm.", "enter": "PHASE: first real strokes. Sliding in. Depth increasing. Do not jump to pounding.", "mid": "PHASE: mid-act. Full rhythm. In-and-out readable.", "deep": "PHASE: buried / bottomed out / held deep. Tiny movement, pressure, clench.", "wreck": "PHASE: wrecked. Sloppy, noisy, composure gone. Same position as the rest of the scene.", "finish": "PHASE: the finish beat. Stay on the bodies. No cutaway.", "after": "PHASE: afterglow. Still joined or just pulled out. Breath, leak, hands, no new position."})

MOOD = _obj({"soft": _arr(["tender, unhurried", "intimate and quiet", "worshipful"]), "mid": _arr(["focused and filthy", "skilled, mutual", "hungry but paced"]), "hard": _arr(["urgent, sloppy", "pornographic", "sweaty and loud"]), "raw": _arr(["obscene on purpose", "mean and wet and wanted", "animal, no dignity in the frame"])})

HANDS = _arr(["fist in the hair", "hands spreading ass or thighs", "hand on a throat, shown pressure, air still happening", "hands on breasts from behind", "nails in an ass cheek", "hand reaching back to pull them deeper", "two hands slamming a waist", "fingers in the receiver's mouth", "hand on the clit while a cock works a hole", "holding ankles apart", "pinning wrists", "guiding a head onto a cock"])

ROUGH = _arr(["spank timed to a thrust", "hair wrapped around a fist", "hand on the throat, wanted", "held down by the back of the neck", "spank and grab"])

EYES = _arr(["eye contact over the act", "looks back over a shoulder", "eyes shut, mouth open", "giver watches the hole take it", "looks into lens / POV on the deep stroke", "eyes wet, still looking up"])

KISS = _arr(["sloppy kiss between strokes", "bite then kiss on a shoulder", "open mouths together while hips keep moving"])

TALK = _obj({"soft": _arr(["stay", "a hum, no words"]), "mid": _arr(["look at me", "don't stop"]), "hard": _arr(["take it", "again"]), "raw": _arr(["fucking take it", "more"])})

AUDIO = _obj({"soft": _arr(["breath, faint wet, skin; no music", "soft mouth, one small moan; no score"]), "mid": _arr(["wet in-out or suction, two breathing patterns; no music", "rhythmic skin, swallowed moan; room tone"]), "hard": _arr(["hip slap, wet hole or sloppy mouth, a groan; no music", "obscene close wetness; no score"]), "raw": _arr(["ugly wet: gag or slap, grunt on the shove; no music", "close-mic wreck, then back on it; no score"])})

AUDIO_STAGE = _obj({"intro": "Quiet ambient. Soft breath. Light cloth rustle when a hand moves. No sex wet. No mouths eating.", "tease": "Quiet ambient. Fabric slide. A small exhale. Skin on cloth. No oral wet. No chew.", "hj": "Close-mic hand on cock: skin slide, a wet fist, a soft stroke tick. Breath. No mouth on food. No chew. No crunch.", "bj": "Close-mic blowjob foley only: wet lips sealing on skin, saliva strings, a soft suction release when her mouth slides, air through her nose, a muffled hum. The wet is spit on skin, not food. No chewing. No crunch. No biting. No eating. No chips. No jaw grinding. Teeth stay still except to hold a seal.", "breast": "Skin on skin. Soft breast-flesh slide. Her breath. A faint wet smear, not a mouth on food.", "sex": "Skin slap at the hips. Wet of a hole, not a mouth eating. Two breath patterns. A moan on the thrust. No chew. No crunch.", "cum": "A held breath, then wet pulses and drip on skin. If her mouth is on him: saliva and swallow of fluid, not food. No chew. No crunch. Cum sound is a wet pulse and drip, not a gunshot, not a 50 cal."})

FORMAT = _obj({"interview": _obj({"label": "interview / casting", "spine": "FORMAT interview. She treats the lens as the person asking. Each act is her next answer. He is the other body in frame.", "intro": "FORMAT interview. She faces the lens. She nods or talks a short line. Hands stay ordinary. SFW.", "tease": "FORMAT interview. The question is her body. She opens or lifts cloth a little, then checks the lens.", "hj": "FORMAT interview. She answers with her hands on his cock. She glances at the lens between strokes. No mouth.", "bj": "FORMAT interview. She answers with her mouth on his cock. She looks up at the lens, then back to the work.", "breast": "FORMAT interview. She answers with her chest on his cock. She still plays to the lens.", "sex": "FORMAT interview. She answers by taking him. She throws one look at the lens on a thrust.", "cum": "FORMAT interview. Last answer. He cums. She keeps a sliver of lens-awareness.", "talk": "dirty", "mood": "focused"}), "bet": _obj({"label": "lost bet", "spine": "FORMAT lost bet. She lost. He collects. Each act is the next piece of the debt.", "intro": "FORMAT bet. She just lost. She scoffs, swallows, looks at him, looks away. SFW. She does not leave.", "tease": "FORMAT bet. First pay is showing. She moves cloth like she hates that she has to, then keeps going.", "hj": "FORMAT bet. Her fist on his cock is pay. She can glare or smirk. Stroke stays on him. No mouth.", "bj": "FORMAT bet. Her mouth on his cock is pay. She can glare up while she works.", "breast": "FORMAT bet. Her chest on his cock is pay. She presses because she owes it.", "sex": "FORMAT bet. Taking him is pay. She can still look pissed while her hips move.", "cum": "FORMAT bet. Last pay. He cums. She takes it because the bet said so.", "talk": "orders", "mood": "brat"}), "stuck": _obj({"label": "stuck", "spine": "FORMAT stuck. She cannot leave the Picture 1 stance. Acts happen from that hold.", "intro": "FORMAT stuck. She tests the hold: a pull, a twist, a look down. She cannot step out. SFW.", "tease": "FORMAT stuck. Cloth shifts because she twists in place. She cannot cover fully.", "hj": "FORMAT stuck. Her hands reach what they can and stroke him from that hold. No mouth.", "bj": "FORMAT stuck. Her mouth takes him from that hold. She cannot pull off and walk.", "breast": "FORMAT stuck. Her chest is used from that hold. She cannot back out.", "sex": "FORMAT stuck. He takes her in that hold. She stays pinned to the stance.", "cum": "FORMAT stuck. He cums while she is still held. She cannot leave after.", "talk": "protest", "mood": "teary"}), "robbed": _obj({"label": "robbed", "spine": "FORMAT robbed. He has her. Acts happen because he keeps her in frame.", "intro": "FORMAT robbed. She freezes, then tracks his hands. Breath short. SFW.", "tease": "FORMAT robbed. He moves her cloth. She flinches, then holds still.", "hj": "FORMAT robbed. He puts her hand on his cock. She strokes because he keeps it there. No mouth.", "bj": "FORMAT robbed. He puts her mouth on his cock. She works because he holds her there.", "breast": "FORMAT robbed. He uses her chest on his cock. She braces.", "sex": "FORMAT robbed. He takes her. She stays in his grip.", "cum": "FORMAT robbed. He cums on or in her. She stays where he put her.", "talk": "protest", "mood": "unwilling"}), "webcam": _obj({"label": "paid webcam", "spine": "FORMAT webcam. She sells the act to the lens. She angles work so the lens can read it.", "intro": "FORMAT webcam. She greets the lens. A small wave or a practiced smile. SFW.", "tease": "FORMAT webcam. She shows for the lens. Slow cloth, then a check that the frame still has her.", "hj": "FORMAT webcam. She strokes him toward the lens. She looks at the work, then at the lens. No mouth.", "bj": "FORMAT webcam. She sucks him for the lens. She turns just enough that the mouth-work reads.", "breast": "FORMAT webcam. She puts her chest on him for the lens. She presents the squeeze.", "sex": "FORMAT webcam. She takes him for the lens. She sells the bounce.", "cum": "FORMAT webcam. He cums for the lens. She holds the finish where it can be seen.", "talk": "dirty", "mood": "proud"}), "walkin": _obj({"label": "walk-in", "spine": "FORMAT walk-in. He is already in her scene. She was not ready. The acts start from that shock.", "intro": "FORMAT walk-in. She startles. Eyes go to him. A half-step or a held breath. SFW.", "tease": "FORMAT walk-in. Hands find cloth because he is here. She covers, then the cloth still moves.", "hj": "FORMAT walk-in. After the shock her hand is on his cock. The stroke starts clumsy, then holds. No mouth.", "bj": "FORMAT walk-in. After the shock her mouth is on his cock. She commits mid-take.", "breast": "FORMAT walk-in. After the shock her chest is on him. Close and sudden.", "sex": "FORMAT walk-in. After the shock he is inside her. The take starts from the surprise.", "cum": "FORMAT walk-in. He cums in the same surprise. She is still catching up.", "talk": "dirty", "mood": "shy"}), "makeup": _obj({"label": "make-up sex", "spine": "FORMAT make-up. The fight just ended. Heat is still on their faces. Acts are the make-up.", "intro": "FORMAT make-up. Jaw tight. She looks at him like the last word is unfinished. SFW.", "tease": "FORMAT make-up. Hands grab cloth, not gentle. She pulls him or he pulls her.", "hj": "FORMAT make-up. Her fist on his cock is angry and hungry at once. No mouth.", "bj": "FORMAT make-up. Her mouth on his cock is the first yield. Still sharp in the eyes.", "breast": "FORMAT make-up. Her chest on him is rough press, not a show.", "sex": "FORMAT make-up. He takes her hard to end the fight. She meets it.", "cum": "FORMAT make-up. He cums. The fight ends on that pulse.", "talk": "dirty", "mood": "angry"}), "firstdeal": _obj({"label": "first-time deal", "spine": "FORMAT first deal. She agreed. She has not done these acts before. Motion stays unsure.", "intro": "FORMAT first deal. She agreed. She looks at him, then down. Hands fidget. SFW.", "tease": "FORMAT first deal. Cloth moves slow and awkward. She checks his face after each small reveal.", "hj": "FORMAT first deal. First time her hands work his cock. Grip hunts a rhythm. She watches the fist. No mouth.", "bj": "FORMAT first deal. First time her mouth is on his cock. Shallow, careful, she learns the depth.", "breast": "FORMAT first deal. First time her chest is on him. She adjusts, unsure of the press.", "sex": "FORMAT first deal. First time he is inside her. She takes him slow and reads the feeling.", "cum": "FORMAT first deal. He cums. She startles at the pulse, then stays.", "talk": "off", "mood": "scared"}), "cuck": _obj({"label": "someone watches", "spine": "FORMAT watched. A third body already in this scene watches. She knows.", "intro": "FORMAT watched. Her eyes flick to the watcher, then back. She knows she is seen. SFW.", "tease": "FORMAT watched. She shows while being watched. A pause to see if the watcher is still looking.", "hj": "FORMAT watched. She strokes him while being watched. She can look at the work or at the watcher. No mouth.", "bj": "FORMAT watched. She sucks him while being watched. Shame or heat in the glance aside.", "breast": "FORMAT watched. Her chest is on him while being watched. She presents and hides in the same beat.", "sex": "FORMAT watched. He takes her while being watched. She feels the extra eyes.", "cum": "FORMAT watched. He cums while being watched. She cannot hide the finish.", "talk": "dirty", "mood": "shy"}), "blackmail": _obj({"label": "blackmail pay", "spine": "FORMAT blackmail. She pays. Each act is the next piece of the pay.", "intro": "FORMAT blackmail. She knows why she is here. Face goes flat or tight. SFW.", "tease": "FORMAT blackmail. She starts to pay. Cloth moves because she has to, not because she wants to.", "hj": "FORMAT blackmail. This stroke is pay. Her fist works. Her face stays elsewhere. No mouth.", "bj": "FORMAT blackmail. This suck is pay. She keeps her mouth on him because the pay is due.", "breast": "FORMAT blackmail. This chest work is pay. She presses because she was told.", "sex": "FORMAT blackmail. This fuck is pay. She takes him to close the debt.", "cum": "FORMAT blackmail. He cums. Last pay. She stays through it.", "talk": "orders", "mood": "unwilling"})})

STYLE = _obj({"home": _obj({"label": "homemade handheld", "d": "mcu", "cam": "STYLE homemade handheld. Same cheap phone or camcorder for every shot. Dirty handheld, small shake. Autofocus hunts once. Frame is a little late. Not a studio. Not a trip to a new angle.", "framing": "medium close-up on the female. About one arm away from her. Her face and chest fill the frame. The backdrop barely reads.", "ang": "same homemade angle on her every shot: eye-level or a little high, slightly crooked, aimed at her face then her chest. Do not switch to a new side of her.", "lock": "CAMERA LOCK: stay on the female. Same distance, about an arm away. Same high-or-eye homemade angle. Do not jump to a wide new backdrop.", "stab": "dirty handheld, slight shake", "move": "controlled handheld, no whip, keep her face in frame", "speed": "camera speed slow", "audio": "Phone mic close. Ambient hiss. Handling noise. Uneven level. No studio mix."}), "set": _obj({"label": "porn set", "d": "mcu", "cam": "STYLE porn set. Same clean paid camera for every shot. Tripod or slider. Skin lit on purpose. Not a phone. Not security-cam.", "framing": "medium close-up on the female. About two metres from her. Her torso and face composed in the center.", "ang": "same set angle on her every shot: eye-level, straight-on or a mild three-quarter on her face. Do not drop the camera low unless written. Do not go behind her unless the act already faces that way.", "lock": "CAMERA LOCK: stay on the female. Same medium-close distance. Same eye-level set angle. Do not change lens or side mid-take.", "stab": "tripod-still", "move": "locked-off static, only bodies move", "speed": "camera speed slow", "audio": "Clean close-mic. No extra hiss. No phone handling. Still no music."}), "selfie": _obj({"label": "phone selfie", "d": "cu", "cam": "STYLE phone selfie. She holds the phone. Front camera. Arm-length. Same phone, same hand, every shot. Not a third-person crew.", "framing": "close-up front camera on the female. Arm-length from her face. Her face is large. Her body falls off the bottom.", "ang": "same selfie angle on her every shot: phone at her eye line or a little above, pointed back at her face. The lens stays in front of her. Do not flip to a rear crew shot.", "lock": "CAMERA LOCK: stay on the female's face from the phone she holds. Arm-length. Front camera. Same angle every shot.", "stab": "controlled handheld", "move": "micro-sway only, keep her face centered", "speed": "camera speed very slow", "pov": True, "audio": "Phone mic at arm length. Voice and wet are close and clipped. No boom mic."}), "sec": _obj({"label": "security cam", "d": "loose", "cam": "STYLE security camera. Same high corner for every shot. Wide, a little soft. Static lock. No HUD text invented. Not handheld. Not selfie.", "framing": "loose wide from the high corner. The female is readable in the same backdrop, not a face close-up. Bodies small in the frame.", "ang": "same security angle every shot: high corner looking down on her, about three to four metres away, slightly wide. Do not come down to her face. Do not move the box.", "lock": "CAMERA LOCK: same high corner. Same distance from her. Looking down on the female. Static. No new camera.", "stab": "tripod-still", "move": "locked-off static, only bodies move", "speed": "camera speed very slow", "audio": "Thin distant mic. Bodies a bit far. No close spit. No music."}), "webcam": _obj({"label": "PC webcam livestream", "d": "mcu", "cam": "STYLE PC webcam livestream. Same laptop webcam for every shot. Fixed laptop webcam. Do not invent furniture. No chat UI invented.", "framing": "medium close-up from the laptop on the female. About an arm from her face. Face and torso.", "ang": "same webcam angle on her every shot: slightly high, looking down at her face and chest. The lens stays in front of her. Do not walk around her.", "lock": "CAMERA LOCK: stay on the female from the laptop. Same distance. Same slight-high front angle. Fixed cam.", "stab": "webcam-still, cheap digital", "move": "locked-off static, only bodies move", "speed": "camera speed very slow", "audio": "Laptop mic close. Room hiss. Keyboard click optional. Voice and wet close and thin. No studio mix. No music. No stream stinger."}), "mirror": _obj({"label": "mirror filming", "d": "mcu", "cam": "STYLE mirror filming. Same phone filming the same mirror. The female is the reflection. Phone rectangle stays in the glass. Same backdrop as Picture 1.", "framing": "medium close-up on the female in the mirror. About two arms from the glass. Phone rectangle visible. Her face and chest in the reflection.", "ang": "same mirror angle every shot: straight into the glass at her chest height. The lens looks at her reflection, not a second camera behind her.", "lock": "CAMERA LOCK: stay on the female in the mirror. Same distance to the glass. Same chest-height angle. Do not leave the mirror.", "stab": "controlled handheld, the phone hand shakes a little", "move": "micro-sway only, keep her reflection centered", "speed": "camera speed very slow", "pov": True, "audio": "Phone mic close. Room bounce. Voice and wet bounce. No music. No crew."}), "nightcam": _obj({"label": "cheap camcorder night", "d": "cu", "cam": "STYLE cheap camcorder night. Same on-camera light. Near skin is hot. Background crushed black. Same camcorder every shot.", "framing": "close-up on the female. About one metre from her. Hot face and chest. The backdrop falls off in the dark.", "ang": "same nightcam angle on her every shot: slightly high from the light, aimed at her face. Do not swing around her. Do not go wide.", "lock": "CAMERA LOCK: stay on the female. About one metre. Same slightly-high lit angle. Same camcorder.", "stab": "dirty handheld, slight shake", "move": "controlled handheld, no whip, keep her face in the light", "speed": "camera speed slow", "audio": "On-camera mic. Room hiss. Light handling noise. Wet and breath close. No music. No boom."}), "camcorder": _obj({"label": "cheap camcorder", "d": "cu", "cam": "STYLE cheap camcorder. Same handheld camcorder every shot. Tape grain. Autofocus hunts once. White balance a little off. On-camera mic. Do not add extra light. Do not crush the image to night. Not a phone selfie. Not security-cam. Not cinema.", "framing": "close-up on the female. About one metre from her. Face and chest.", "ang": "same camcorder angle on her every shot: slightly high handheld, aimed at her face. Do not swing around her. Do not go wide.", "lock": "CAMERA LOCK: stay on the female. About one metre. Same slightly-high camcorder angle. Same tape.", "stab": "dirty handheld, slight shake", "move": "controlled handheld, no whip, keep her face in frame", "speed": "camera speed slow", "audio": "On-camera mic. Room hiss. Handling noise. Wet and breath close. No music. No boom."}), "vertical": _obj({"label": "vertical story crop", "d": "cu", "cam": "STYLE vertical story / TikTok crop. Same tall center column every shot. Head and torso first. No like count. No username. No sticker UI.", "framing": "close-up tall crop on the female. About an arm from her. Face and torso stacked in the center. Sides empty or dark.", "ang": "same story angle on her every shot: slightly high phone, pointed down a little at her face, center-weighted. Do not cut to a wide side view.", "lock": "CAMERA LOCK: stay on the female in the tall center. Arm-length. Same slightly-high phone angle. Do not change crop.", "stab": "controlled handheld", "move": "micro-sway only, stay locked on her center stack", "speed": "camera speed very slow", "pov": True, "audio": "Phone mic close. Voice and wet clipped. Room small. No music. No UI sounds."}), "cinematic": _obj({"label": "cinematic coverage", "d": "ms", "cam": "STYLE cinematic coverage. Paid cinema camera. Soft key light. Shallow focus. Each shot is a new setup on the female. Not a phone. Not security-cam. Not a locked webcam.", "framing": "medium shot on the female, backdrop falls soft", "ang": "eye-level three-quarter on her face", "stab": "steadicam-smooth", "move": "slow push-in toward her", "speed": "camera speed slow", "lock": "CAMERA: cinematic. New angle each shot. Stay on the female.", "audio": "Close boom. Clean breath and skin. Ambient low. No music. No phone hiss.", "perShot": _arr([_obj({"d": "ms", "framing": "medium shot on the female, about two metres from her, same backdrop soft behind her", "ang": "eye-level three-quarter on her face", "move": "slow push-in toward her face", "speed": "camera speed slow", "stab": "steadicam-smooth", "lock": "SHOT CAMERA: open on her. Push in from medium to medium-close. Do not cut yet.", "join": "Cinematic open. Camera closes in on her. "}), _obj({"d": "cu", "framing": "close-up on the female's face only, about half a metre, shoulders fall off", "ang": "eye-level, straight on her eyes", "move": "locked-off static, only her face moves", "speed": "camera speed very slow", "stab": "tripod-still", "lock": "SHOT CAMERA: cut to her face. Tight. Hold.", "join": "Cut to her face. Close-up. "}), _obj({"d": "mcu", "framing": "medium close-up on her chest and the act, her face in the top of frame", "ang": "slightly low, looking up her torso", "move": "slow rise up her body to her face", "speed": "camera speed slow", "stab": "slider-smooth", "lock": "SHOT CAMERA: from her body up to her face. Same female.", "join": "Cut. Camera travels up her. "}), _obj({"d": "cu", "framing": "close-up profile of her face, ear and cheek, the act at the edge", "ang": "true 90° profile on her, eye-level", "move": "slow orbit a few degrees around her face, stop", "speed": "camera speed very slow", "stab": "steadicam-smooth", "lock": "SHOT CAMERA: profile on her. Short orbit. Stay on her face.", "join": "Cut to her profile. Camera creeps. "}), _obj({"d": "ms", "framing": "medium shot from behind her shoulder, looking past her at him, her cheek in the foreground", "ang": "over her shoulder, her face in the near edge", "move": "locked-off static, only bodies move", "speed": "camera speed slow", "stab": "tripod-still", "lock": "SHOT CAMERA: over her shoulder. She stays the near subject.", "join": "Cut over her shoulder. "}), _obj({"d": "ecu", "framing": "extreme close-up on her mouth or eyes, skin fills the frame", "ang": "eye-level, centimetres from her face", "move": "locked-off static, only her skin moves", "speed": "camera speed very slow", "stab": "tripod-still", "lock": "SHOT CAMERA: extreme close on her. Do not pull out.", "join": "Cut. Extreme close on her. "})])}), "bodycam": _obj({"label": "bodycam / chest GoPro", "d": "mcu", "cam": "STYLE bodycam. Chest-mounted action cam. Wide. Low. Shakes with his walk. Same mount every shot. Not a crew. Not a phone selfie.", "framing": "wide bodycam on the female. She fills most of the frame. Horizon tilts with his chest.", "ang": "same bodycam angle every shot: from his chest, looking slightly down at her. Lens close. Do not lift off his body.", "lock": "CAMERA LOCK: stay on the female from the chest cam. Same wide close distance. Same down-angle. Mounted. Shake is his body.", "stab": "dirty handheld, chest-mounted shake", "move": "camera follows his chest, small bounce, no whip", "speed": "camera speed medium", "pov": True, "audio": "On-cam mic on his chest. Breath close. Bodies thud. Harsh. No music."}), "gif": _obj({"label": "porn GIF loop", "d": "cu", "cam": "STYLE porn GIF. Tight crop. Tiny move. Same frame every shot like a loop. No new angle. Keep the same backdrop tight.", "framing": "close-up on the join and her. Tight. Almost no background.", "ang": "same GIF angle every shot: locked on her at the act. Do not reframe.", "lock": "CAMERA LOCK: same tight crop on the female. Same distance. Same angle. Loop energy. Do not pull out.", "stab": "tripod-still", "move": "micro-sway only, keep the same crop", "speed": "camera speed very slow", "audio": "Close wet and breath only. Keep the same backdrop tight. No music."}), "interview": _obj({"label": "interview then drop", "d": "mcu", "cam": "STYLE interview then drop. Shot 1 is a talking-head on her. Later shots drop to the act. Same camera family. Same backdrop.", "framing": "medium close-up on the female face first", "ang": "eye-level on her face", "stab": "tripod-still", "move": "locked-off static, only she moves", "speed": "camera speed slow", "lock": "CAMERA: interview first, then drop to the act. Stay on the female.", "audio": "Close voice first. Then close wet. No music.", "perShot": _arr([_obj({"d": "mcu", "framing": "medium close-up on her face and shoulders. Talking-head. The act is not the frame yet.", "ang": "eye-level, straight on her face", "move": "locked-off static, only her face moves", "speed": "camera speed very slow", "stab": "tripod-still", "lock": "SHOT CAMERA: interview on her face. Hold.", "join": "Interview on her face. "}), _obj({"d": "cu", "framing": "close-up drop to the act on her. Face still readable at the top.", "ang": "slightly high on her", "move": "slow drop along her body to the act", "speed": "camera speed slow", "stab": "slider-smooth", "lock": "SHOT CAMERA: drop from her face to the act.", "join": "Drop to the act. "}), _obj({"d": "mcu", "framing": "medium close-up on her and the act. Face and body.", "ang": "eye-level three-quarter on her", "move": "locked-off static, only bodies move", "speed": "camera speed slow", "stab": "tripod-still", "lock": "SHOT CAMERA: hold on her and the act.", "join": "Hold on the act. "}), _obj({"d": "cu", "framing": "close-up on her face while the act continues below", "ang": "eye-level on her eyes", "move": "locked-off static, only her face moves", "speed": "camera speed very slow", "stab": "tripod-still", "lock": "SHOT CAMERA: back to her face. Act still going.", "join": "Back to her face. "})])}), "flash": _obj({"label": "club-phone flash", "d": "mcu", "cam": "STYLE club-phone flash. Phone camera. On-camera flash pops. Do not rewrite the place light. Flash is the phone, not a lamp, not a window.", "framing": "medium close-up on the female. Phone distance. Harsh flash on her skin. Background falls.", "ang": "same phone angle every shot: eye-level or a little high on her face. Front. Do not walk around her.", "lock": "CAMERA LOCK: stay on the female from the phone. Same distance. Flash pops. Do not invent a new light.", "stab": "dirty handheld, slight shake", "move": "controlled handheld, no whip, keep her in frame", "speed": "camera speed medium", "audio": "Phone mic. Harsh. Ambient noise. Flash is picture only. No music."}), "hidden": _obj({"label": "hidden cam", "d": "ms", "cam": "STYLE hidden cam. Low secret camera. Dirty. A bit of foreground blocks the edge. Same lock every shot. Not a high corner. Not a phone in a hand. Not security HUD.", "framing": "medium shot from low, looking at the female. She is readable. A dark edge or object sits in the near foreground and does not move. Same backdrop.", "ang": "same hidden angle every shot: low, slightly off to one side, looking up or level at her. Do not rise to her face as a new camera. Do not walk around her.", "lock": "CAMERA LOCK: stay on the female from the hidden low cam. Same distance. Same side. Same obstruction. Do not replace the backdrop.", "stab": "cheap static, tiny noise", "move": "locked-off static, only bodies move", "speed": "camera speed very slow", "audio": "Thin distant mic. Bodies a bit far. No close spit. No music. No HUD beep."})})

FINISH = _obj({"creampie": _arr(["come inside, stay buried and pulse", "hold after the spill, slow pull, it leaks"]), "pullout": _arr(["pull out and finish on ass, back or stomach", "ropes across breasts or an open mouth"]), "facial": _arr(["facial on lips and cheeks, mouth open", "cum on the tongue held to camera / POV"]), "swallow": _arr(["in the mouth, visible swallow, lick clean", "come in the mouth, giver stays on"]), "mutual": _arr(["receiver comes first, clench drags the other over", "one comes on a tongue while the other spills inside"])})

CLOTHES = _obj({"asref": "CLOTHING: keep the exact garments from Picture 1. Same fabric, same color, same neckline, same hem. Do not redesign the wardrobe. Do not add a second outfit.", "aside": "CLOTHING: same garments as Picture 1. Only pull fabric aside at the crotch or breasts as far as this act needs. Seams and color stay. Do not swap the outfit.", "half": "CLOTHING: sex through the Picture 1 clothes. Same garments stay on the body. Fly, hem or crotch panel is the only opening. Fabric bunches. Do not strip her naked.", "off": "CLOTHING: already naked. Bare skin only. No new shirt. No new pants. Do not dress her mid-clip.", "underwear": "CLOTHING: bra and panties only. Everyday cotton or simple lace. Straps on her shoulders. Waistband on her hips. No outer clothes.", "bralette": "CLOTHING: a soft bralette and boyshorts. Thin straps. Boyshorts sit high on the hip. No jeans. No dress.", "lingerie": "CLOTHING: a matching lingerie set still on while they fuck. Visible straps, lace edges, underwire or elastic. Garters only if already in this look. Do not add a dress over it.", "longline": "CLOTHING: a longline bra that sits down her ribs and matching panties. Band is wide. Cups hold. No outer clothes.", "sheer": "CLOTHING: sheer fabric over her body. Nipples and the join readable through the weave. Seams still there. Not invisible.", "meshtop": "CLOTHING: an open mesh top over underwear. Holes show skin. Bra or nipples readable through the mesh. Bottoms still on under it.", "stockings": "CLOTHING: stockings clipped to a garter belt. Crotch free. Garter straps on her thighs. No pants.", "thighhighs": "CLOTHING: thigh-high stockings only. Elastic holds on her thighs. Nothing else on her torso or hips.", "fishnet": "CLOTHING: fishnet tights or a fishnet bodystocking. A hole at the crotch or the weave ripped there. Diamond pattern readable on her legs.", "robe": "CLOTHING: a robe hanging open off her shoulders. Belt undone. Inner lining shows. She is bare or in underwear under it.", "kimono": "CLOTHING: a kimono or wrap robe open down the front. Sleeves hang. The sash is loose. Bare skin in the gap.", "towel": "CLOTHING: one towel wrapped once and slipping. A hand may hold the top. The tuck is failing. Bare thigh and chest show.", "shirtup": "CLOTHING: her top is pulled up above her breasts. Breasts out. The rest of the garment bunches under her arms. Bottoms can stay.", "dressup": "CLOTHING: her dress is shoved up around her waist in a thick ring of fabric. Hips and the join are bare. The bodice can stay on.", "skirtnone": "CLOTHING: skirt still on. No underwear. The skirt can lift. Bare under it.", "jeanszip": "CLOTHING: jeans or trousers still on her hips. Fly open. Cock or pussy out the zipper. Belt maybe hanging. The rest of the jeans stay.", "jeansthigh": "CLOTHING: jeans shoved to mid-thigh. Denim bunched. Cock or pussy out. She cannot kick them off in this beat.", "pantsdown": "CLOTHING: pants or shorts around her ankles. She is hobbled by them. Bare from the waist down except that puddle of fabric.", "cargodown": "CLOTHING: cargo pants shoved down. Pockets and side bags still readable. Fabric at her thighs or knees. The join is out.", "hoodie": "CLOTHING: an oversized hoodie only. Hem hits upper thigh. Hood can sit on her back. No pants.", "hoodiesocks": "CLOTHING: an oversized hoodie and ankle socks only. Hoodie hem on her thighs. Socks wrinkled. No pants.", "croptop": "CLOTHING: a short crop top, midriff bare, no bottoms. The hem sits under her bust or on her ribs.", "tankpanty": "CLOTHING: a tank top and panties only. Tank straps on her shoulders. Panty waistband on her hips.", "unbutton": "CLOTHING: a button shirt open down the front. Buttons undone. Panels hang. Bra or bare chest in the gap. Bottoms can stay.", "night": "CLOTHING: a sleep shirt or nightgown ridden up her hips. Soft fabric bunched. Bare under it.", "gym": "CLOTHING: gym kit yanked aside. Sports bra or workout shorts still in frame. Elastic and logos readable. The join is open.", "sportsbra": "CLOTHING: a sports bra and tight shorts. One cup or the crotch is yanked aside. Compression fabric still on.", "jersey": "CLOTHING: an oversized sports jersey and nothing under it. Hem on her thighs. Number or stripes readable.", "bikini": "CLOTHING: a bikini. The bottom is pulled aside at the join or the top is tugged off a breast. Ties and triangles stay.", "microkini": "CLOTHING: a micro bikini. Tiny triangles. Strings on her hips. Fabric barely covers. Can be pulled aside.", "slingkini": "CLOTHING: a sling bikini. One strip of fabric between her breasts and between her legs. Most of her torso is bare.", "swim": "CLOTHING: a one-piece swimsuit peeled off her shoulders, bunched at her waist. The join can be pulled aside.", "latex": "CLOTHING: latex or wet-look. Shine on the rubber. A zipper or panel is open at the crotch. It still grips her body.", "leather": "CLOTHING: leather straps or a harness over bare skin. Buckles and rings readable. No full catsuit unless already this look.", "cagebra": "CLOTHING: a strap cage or harness bra. Straps frame her breasts. Bottoms optional. Metal rings readable.", "bodysuit": "CLOTHING: a bodysuit still on. Crotch snapped or pulled aside. Shoulder straps stay. Fabric stretched on her torso.", "pantyhose": "CLOTHING: pantyhose ripped open at the crotch. Runs on her thighs. The waistband still on.", "tights": "CLOTHING: opaque tights ripped open at the crotch. Thick fabric. A hole with frayed edges. Waistband on.", "socks": "CLOTHING: naked except socks. Ankle or crew socks. Bare everything else.", "heels": "CLOTHING: naked except heels. Straps or pumps still on her feet. Bare body.", "office": "CLOTHING: office blouse open, buttons undone, and a pencil or straight skirt hiked to her hips. She still looks dressed from far away.", "suit": "CLOTHING: suit trousers open at the fly or shoved down. A dress shirt can stay. Belt hanging.", "tie": "CLOTHING: a button shirt and a loose tie. Tie still around her neck. Shirt open. Bottoms out of the way.", "scrubs": "CLOTHING: medical scrubs. Drawstring pants yanked down or aside. Top can stay. No new hospital set.", "waitapron": "CLOTHING: a short wait dress and an apron. Skirt and apron hiked. Ties at her waist still knotted.", "coat": "CLOTHING: a coat or jacket on, bare underneath. Lapels open. No shirt. No pants.", "winterbare": "CLOTHING: a heavy winter coat on, bare underneath. Coat hangs open. Boots optional. No street added.", "apron": "CLOTHING: an apron only. Neck strap and waist ties. Bare back and sides. No dress under it.", "teejeans": "CLOTHING: a cotton tee tucked or hanging, and closed jeans. Belt done. Fly zipped. Everyday casual. No skin at the crotch yet.", "tankshorts": "CLOTHING: a tank top and closed shorts. Straps on her shoulders. Shorts buttoned. Casual.", "bandtee": "CLOTHING: a printed band tee and closed jeans. Graphic readable. Casual. Fly zipped.", "tiedtee": "CLOTHING: a tee knotted at her waist, midriff showing, and closed bottoms. Knot sits at her ribs.", "sundress": "CLOTHING: a simple sundress, closed. Thin straps. Hem on her thighs. No underwear rule unless the mess select says so.", "slipdress": "CLOTHING: a bias slip dress, closed. Thin satin or silk. Spaghetti straps. Hem moves when she does.", "sweater": "CLOTHING: a knit sweater and closed pants. Ribbing at the cuffs. Casual, covered.", "offshoulder": "CLOTHING: an off-shoulder sweater. One or both shoulders bare. Knit slouch. Bottoms closed.", "cardigan": "CLOTHING: a cardigan over a top and a skirt. Buttons maybe undone. Casual covered look.", "flannel": "CLOTHING: an open flannel shirt over a tank, and closed bottoms. Plaid readable. Sleeves can be rolled.", "sweats": "CLOTHING: a sweatshirt and sweatpants or a lounge set. Soft fleece. Drawstring. Closed.", "satinpj": "CLOTHING: a satin pajama set. Piping on the collar. Button top and matching pants. Soft sheen.", "buttoned": "CLOTHING: a shirt buttoned to the collar or chest and slacks with the fly closed. Neat.", "polo": "CLOTHING: a polo shirt and a skirt. Collar sits. Skirt closed. Casual neat.", "denimskirt": "CLOTHING: a denim skirt and a tank. Skirt buttoned. Tank straps on.", "overalls": "CLOTHING: denim overalls. One strap dropped off her shoulder. Bib hangs. Can be open at the hip.", "jumpsuit": "CLOTHING: a jumpsuit zipped or buttoned. One piece from chest to ankle. Closed.", "jumpsuitopen": "CLOTHING: a jumpsuit unzipped to her navel or lower. The join can be reached. Sleeves still on.", "raincoat": "CLOTHING: a raincoat over ordinary clothes. Plastic or coated fabric. Hood down. Clothes under it stay.", "bootscoat": "CLOTHING: a long coat and boots, fully dressed. Coat closed or half-open over real clothes. No bare-under unless the mess select wrecks it.", "yoga": "CLOTHING: a matching yoga set. Crop or tank and leggings. Compression fabric. Closed at the waist.", "bikeshorts": "CLOTHING: tight bike shorts pulled aside at the crotch. Waistband still on. A top can stay.", "rippedtee": "CLOTHING: a ripped tee. Holes show skin. Collar stretched. Bottoms can stay.", "wetshirt": "CLOTHING: a wet light shirt clinging. Fabric translucent on her breasts. Seams dark with water. Bottoms can stay.", "wetjeans": "CLOTHING: wet jeans, fly open. Dark denim clinging to her thighs. The join is out the zipper.", "thongonly": "CLOTHING: a thong only. Thin waistband. Back string. Nothing on her chest.", "crotchless": "CLOTHING: crotchless panties. The hole is built in. A bra can stay. No pants.", "openbra": "CLOTHING: an open or unhooked bra, nothing else. Cups hang. Straps slack.", "cupless": "CLOTHING: a cupless bra that frames her breasts and does not cover nipples. Bottoms optional.", "pasties": "CLOTHING: pasties on her nipples and almost no other fabric. Bare hips.", "jock": "CLOTHING: a jock or pouch only. Straps on her hips. The rest bare.", "minidress": "CLOTHING: a tiny minidress riding up. Hem at her hips or higher. Tight fabric.", "bodycon": "CLOTHING: a tight bodycon dress shoved up her waist. Stretch fabric. Bodice still on.", "cocktaildress": "CLOTHING: a cocktail dress shoved up. Fancy fabric, maybe sequins or satin. Hiked for the act. Same backdrop.", "cutoutdress": "CLOTHING: a dress with cutouts at the waist, chest or hips. Skin in the holes. Can be hiked.", "wrapdress": "CLOTHING: a wrap dress falling open. The tie is loose. Inner lining and bare skin in the gap.", "pvc": "CLOTHING: pvc or vinyl. Hard shine. Zipper open at the crotch. It still holds her shape.", "corset": "CLOTHING: a corset cinched on her waist. Crotch free. Laces or hooks on the back. No pants.", "bustier": "CLOTHING: a bustier only. Structured cups and boning. No bottoms.", "collaronly": "CLOTHING: a collar on her neck, otherwise bare. Buckle or ring readable.", "chokerheels": "CLOTHING: a choker and heels only. Bare body between them.", "bodychain": "CLOTHING: a body chain only. Thin metal on her torso and hips. Otherwise bare.", "maid": "CLOTHING: an adult maid dress hiked. Short skirt and apron. White trim. The join is reachable. Not a child costume.", "bunny": "CLOTHING: a bunny-style bodysuit. Panel open at the crotch. Straps and cuffs can stay. No new club.", "silkwrap": "CLOTHING: a silk wrap slipping off her shoulder. Thin cloth. Bare skin under the slide.", "velvetgown": "CLOTHING: a heavy velvet gown shoved up. Thick pile. Hiked at the waist. Bodice can stay.", "ritualrobe": "CLOTHING: a ritual robe open down the front. Long cloth. Bare in the gap. No new temple.", "travelercloak": "CLOTHING: a travel cloak still on. Clothes under it yanked aside. Cloak hangs.", "chainmail": "CLOTHING: ornamental mail or metal scales over bare skin. Gaps show flesh. Not full armor.", "elfsilk": "CLOTHING: thin otherworld silk. Almost sheer. Draped, not a modern tee.", "priestess": "CLOTHING: a priestess wrap. One shoulder bare. Cloth knotted. No new temple.", "goddess": "CLOTHING: a goddess drape. Cloth over one shoulder and around her hips. A lot of skin. No new hall.", "sari": "CLOTHING: a sari slipping. Pleats and a pallu. Midriff can show. Fabric still wrapped, not a new room.", "cheongsam": "CLOTHING: a cheongsam or tight collar dress hiked. Side slit open high. Fabric still on her torso.", "coinbelt": "CLOTHING: a coin belt on her hips and a thin veil or top. Bare midriff. Coins readable.", "hospitalgown": "CLOTHING: a thin hospital gown, open at the back or hiked. Ties at the neck. No new ward.", "tornnight": "CLOTHING: a torn nightgown hanging off one shoulder. Ripped hem. Soft fabric wrecked.", "dirtyshirt": "CLOTHING: one dirty oversized shirt only. Stains. Hem on her thighs. No pants.", "ragged": "CLOTHING: ragged clothes hanging off her. Torn edges. Not a full new outfit.", "occult": "CLOTHING: a black occult robe, open. Dark cloth. Bare in the gap. No new chapel.", "wetblack": "CLOTHING: soaked black fabric clinging to her. Dark, heavy with water. Shape of her body through it.", "widow": "CLOTHING: a black dress ripped at the chest or hiked. Formal fabric wrecked. Same backdrop.", "jewelry": "CLOTHING: jewelry only. Necklace, earrings, maybe a bracelet. Otherwise bare.", "socksandshirt": "CLOTHING: an oversized shirt and socks only. Shirt hem on her thighs. No pants.", "boytee": "CLOTHING: an oversized boyfriend tee only. Shoulders slouch. Hem mid-thigh. No pants.", "onesie": "CLOTHING: a onesie or romper unzipped down the front. The zipper is low. Bare in the gap."})

CLOTH_MESS = _obj({"asref": "CLOTHING MESS: keep the same rumple as Picture 1. Do not suddenly wreck or neat the clothes.", "neat": "CLOTHING MESS: clothes still sit on her the way they were put on. Hems even. Nothing bunched around her knees. Fabric is worn, not a pile.", "displaced": "CLOTHING MESS: clothes are shoved and bunched. One shoulder bare or one thigh stripped. Fabric in a roll at her waist or under her breasts. Still the same garments.", "wrecked": "CLOTHING MESS: clothes are wrecked. Stretched neck, spit on the fabric, waistband around her thighs or knees. Same garments, ruined on her body."})

MAN_CLOTHES = _obj({"asref": "MAN CLOTHING: like the reference. Do not redesign his clothes.", "nude": "MAN CLOTHING: he is nude. No shirt. No pants. Cock out.", "jeanszip": "MAN CLOTHING: his jeans or trousers are open. His cock is out the fly. The rest of the jeans stay on.", "jeansdown": "MAN CLOTHING: his jeans are shoved to mid-thigh. Cock out. Shirt may stay.", "pantsdown": "MAN CLOTHING: his pants are at his ankles. Cock out.", "underwear": "MAN CLOTHING: underwear only. Cock out or tenting.", "boxers": "MAN CLOTHING: boxers. His cock is out the fly or the waist.", "briefs": "MAN CLOTHING: briefs pulled aside. Cock out.", "jock": "MAN CLOTHING: jock only. Cock out the pouch.", "tee": "MAN CLOTHING: a tee still on. Bottom off. Cock out.", "shirtopen": "MAN CLOTHING: shirt open. Cock out. No closed fly.", "suit": "MAN CLOTHING: suit trousers open, shirt still on. Cock out the fly.", "sweats": "MAN CLOTHING: sweats shoved down. Cock out.", "shorts": "MAN CLOTHING: shorts pulled aside. Cock out.", "robe": "MAN CLOTHING: open robe. Cock out.", "towel": "MAN CLOTHING: a towel slipping. Cock out.", "hoodie": "MAN CLOTHING: hoodie still on. Cock out. No closed fly.", "tank": "MAN CLOTHING: tank top on. Bottom off. Cock out.", "belt": "MAN CLOTHING: belt open. Pants shoved. Cock out.", "cargo": "MAN CLOTHING: cargo pants open. Cock out.", "leather": "MAN CLOTHING: leather pants open. Cock out.", "track": "MAN CLOTHING: tracksuit pants shoved down. Cock out.", "socks": "MAN CLOTHING: socks only. Cock out.", "apron": "MAN CLOTHING: apron only. Cock out.", "raincoat": "MAN CLOTHING: raincoat open. Bare under. Cock out.", "uniform": "MAN CLOTHING: uniform shirt on. Fly open. Cock out.", "wettee": "MAN CLOTHING: wet tee clinging. Bottom off. Cock out.", "coat": "MAN CLOTHING: coat on. Nothing under. Cock out.", "tie": "MAN CLOTHING: shirt and tie on. Fly open. Cock out."})

PLACE = _obj({"asref": "LOCATION: like the reference. Do not invent a new place. Do not copy a different room from another image.", "bedroom": "LOCATION: bedroom, rumpled bed. No house tour.", "sheets": "LOCATION: crumpled sheets only. No room tour.", "hotel": "LOCATION: hotel bed, one lamp, anonymous.", "motel": "LOCATION: cheap motel, dark wood, a mirror if it helps the frame.", "sofa": "LOCATION: living-room sofa.", "floor": "LOCATION: on a carpet or rug. Camera stays on the bodies.", "wall": "LOCATION: up against an interior wall.", "door": "LOCATION: against a closed door.", "kitchen": "LOCATION: kitchen counter or table edge.", "bath": "LOCATION: bathroom, tile and a mirror fragment.", "shower": "LOCATION: shower, steam, wet tile.", "tub": "LOCATION: edge of a bathtub.", "desk": "LOCATION: desk or office table.", "office": "LOCATION: empty office after hours. No extra workers.", "chair": "LOCATION: armchair or dining chair.", "stairs": "LOCATION: indoor stair landing.", "window": "LOCATION: interior in front of a window.", "closet": "LOCATION: tight closet or dressing space.", "fitting": "LOCATION: fitting room, mirror, curtain. No shoppers.", "car": "LOCATION: back seat of a car.", "frontseat": "LOCATION: front seat, console in the way.", "garage": "LOCATION: parked garage, dim.", "hallway": "LOCATION: apartment hallway. Empty.", "balcony": "LOCATION: private balcony at night.", "rooftop": "LOCATION: rooftop terrace at night.", "pool": "LOCATION: pool edge or sun lounger.", "hot tub": "LOCATION: hot tub rim.", "gym": "LOCATION: empty gym or locker bench. No crowd.", "sauna": "LOCATION: sauna bench, wood slats.", "studio": "LOCATION: seamless studio, dark paper.", "loft": "LOCATION: loft, big windows, mattress on the floor.", "penthouse": "LOCATION: penthouse glass. City only as bokeh.", "cabin": "LOCATION: cabin bedroom, wood walls.", "tent": "LOCATION: tent interior.", "woods": "LOCATION: woods. No path tour. Bodies stay the frame.", "beach": "LOCATION: beach towel at dusk.", "alley": "LOCATION: alley wall at night. No crowd.", "clubbath": "LOCATION: club bathroom stall. Empty.", "greenroom": "LOCATION: backstage couch.", "van": "LOCATION: cargo van interior.", "laundry": "LOCATION: laundry room, machines in the background, no tour.", "porch": "LOCATION: back porch at night. No street.", "diner": "LOCATION: empty diner booth at night. No staff.", "castlebed": "LOCATION: castle bed, heavy drapes, stone behind. No castle tour.", "stonehall": "LOCATION: stone hall, torch light. Empty.", "dungeon": "LOCATION: stone chamber, furs on the floor. Empty.", "temple": "LOCATION: temple interior, candles. Empty.", "throne": "LOCATION: throne dais, empty court.", "tavernloft": "LOCATION: tavern loft, wood beams. No patrons in frame.", "tower": "LOCATION: high tower room, one night window.", "faegrove": "LOCATION: glowing grove. No path tour. Bodies stay the frame.", "icehall": "LOCATION: pale ice hall. Empty.", "ruins": "LOCATION: overgrown ruins at night. No tour.", "abandoned": "LOCATION: abandoned house, peeling paper. Empty.", "attic": "LOCATION: attic, low beams, dust light.", "basement": "LOCATION: basement, one bulb. Empty.", "chapel": "LOCATION: empty chapel at night.", "greenhouse": "LOCATION: dead greenhouse, glass and dry plants.", "morgue": "LOCATION: empty tiled back room. No staff.", "theater": "LOCATION: dark unused theater room. Empty.", "graveedge": "LOCATION: cemetery edge at night. No crowd.", "flooded": "LOCATION: flooded room, standing water.", "redroom": "LOCATION: spare room in red light. Empty.", "warehouse": "LOCATION: empty warehouse corner."})

PLACE_LIGHT = _obj({"asref": "Light stays as the reference.", "day": "Daylight from a window.", "lamps": "Warm lamps.", "dim": "Dim, practicals only.", "neon": "Cheap neon / sign spill.", "night": "Night interior.", "harsh": "Harsh overhead.", "candle": "Candle light, warm flicker.", "moon": "Cold moonlight through a window.", "storm": "Storm light, brief flashes.", "red": "Red practical light."})

def pick(a=None):
    if (((not (a))) or ((not (_len(a))))):
        return a
    return _get(a, _floor(((_random()) * (_len(a)))))

POOL = _obj({"introDo": _arr(["look", "wave", "sit", "walk", "turn", "talk", "lean", "hair", "smile", "stand", "sitedge", "cross", "stretch", "yawn", "phone", "door", "mirror", "fixcloth", "sitclose", "nod", "point", "drink", "wait", "kneelsoft", "tiehair", "kickshoes", "sitfloor", "leanwall", "lookhim", "shrug", "adjustsit", "foldhands", "rubeyes", "comein", "takehand", "sitwith", "leanhim", "kisscheek", "callhim", "patseat", "hugbrief", "turnaway", "stepback", "pushhand", "armsx", "lookdoor", "sitfar", "shakehead", "holdcloth", "glare", "scoff", "snaptalk", "argue", "shove", "slaphand", "staredown", "block", "turnback", "refusesit", "finger", "jaw"]), "teaseDo": _arr(["strap", "hem", "turn", "lift", "bend", "touch", "unzip", "thigh", "neck", "sitopen", "flash", "waist", "asidep", "hips", "grind", "lap", "crawl", "lieback", "squeeze", "ass", "licklips", "hairtoss", "pullhim", "trace", "kissneck", "ear", "straddle", "pushdown", "guidehand", "bitelip", "skirtup", "braoff", "peek", "spin", "onallfours", "foot", "undobelt", "shirtuphim", "closehips", "whisper", "mirrorpose", "hippop", "slowundress", "braopen", "pantypeel", "wetfinger", "sitonthigh", "handswalk", "lookbackcrawl", "rubclothed", "showpanties", "kneesqueeze", "startundress", "puthishand", "openforhim", "pullhip", "showhim", "kissdown", "climbhim", "beglook", "coverup", "holdhem", "twistaway", "pushchest", "clampknees", "fixstrap", "turnface", "grabwrist"]), "hjPos": _arr(["kneel", "lap", "sit", "side", "himlie", "stand", "between", "proneglute", "behind", "spoon", "sitspread", "shestand", "bothkneel", "shelie", "thighsit", "fly", "under", "overhand"]), "hjGrip": _arr(["one", "two", "twist", "head", "balls"]), "hjLook": _arr(["cam", "him", "cock", "down", "shut", "side"]), "hjTempo": _arr(["slow", "even", "fast"]), "hjExp": _arr(["first", "new", "exp", "master"]), "bjExp": _arr(["first", "new", "exp", "master"]), "brExp": _arr(["first", "new", "exp", "master"]), "sxExp": _arr(["first", "new", "exp", "master"]), "bjPos": _arr(["kneel", "edge", "stand", "lap", "floor", "side", "lyingback", "edgehead", "himlie", "sitbetween", "wall", "bededge", "allfours", "squat", "sidelie", "sixty", "under", "chair", "desk", "coucharm", "table", "reverse", "pronehim", "liftleg", "doublehand", "betweenlegs", "standing69", "proneglute"]), "bjDepth": _arr(["lick", "lips", "half", "full", "deep"]), "bjLook": _arr(["up", "cam", "him", "cock", "down", "shut", "side"]), "bjWet": _arr(["clean", "wet", "sloppy"]), "bjTempo": _arr(["slow", "even", "fast"]), "bjHands": _arr(["base", "two", "balls", "thighs", "none"]), "brKind": _arr(["titfuck", "worship", "squeeze", "lick", "reverse", "under", "spit", "slaphead", "presswalk", "nipplesuck", "facepress", "oil", "holdout", "sideboob"]), "sxKind": _arr(["vaginal", "anal"]), "sxPos": _arr(["missionary", "doggy", "cowgirl", "standing", "side", "seated", "folded", "prone"]), "sxBounce": _arr(["none", "small", "medium", "hard"]), "cumWhere": _arr(["mouth", "swallow", "tongue", "face", "lips", "breasts", "stomach", "back", "ass", "hand", "inside", "pullout"]), "mood": _arr(["calm", "shy", "eager", "hungry", "playful", "needy", "intense", "spaced", "tired", "sweet", "brat", "focused", "drunk", "scared", "proud", "angry", "sleepy", "smug", "lost", "teary", "giggle", "unwilling", "veryunwilling"]), "fPleasure": _arr(["cold", "flat", "held", "warm", "moan", "loud", "gasp", "cryout", "scream", "orgasm"]), "inFace": _arr(["cold", "flat", "held", "warm", "moan", "loud", "gasp", "cryout", "scream", "orgasm"]), "teFace": _arr(["cold", "flat", "held", "warm", "moan", "loud", "gasp", "cryout", "scream", "orgasm"]), "hjFace": _arr(["cold", "flat", "held", "warm", "moan", "loud", "gasp", "cryout", "scream", "orgasm"]), "bjFace": _arr(["cold", "flat", "held", "warm", "moan", "loud", "gasp", "cryout", "scream", "orgasm"]), "brFace": _arr(["cold", "flat", "held", "warm", "moan", "loud", "gasp", "cryout", "scream", "orgasm"]), "sxFace": _arr(["cold", "flat", "held", "warm", "moan", "loud", "gasp", "cryout", "scream", "orgasm"]), "cuFace": _arr(["cold", "flat", "held", "warm", "moan", "loud", "gasp", "cryout", "scream", "orgasm"]), "manLook": _arr(["asref", "normal", "ugly", "handsome", "rough"]), "manBody": _arr(["asref", "skinny", "average", "fat", "obese", "muscular", "stocky"]), "manMood": _arr(["calm", "hungry", "rough", "gentle", "smug", "focused", "eager"]), "manAge": _arr(["18", "20", "25", "30", "40", "50", "60", "70", "80", "90"]), "manSkin": _arr(["pale", "fair", "light", "olive", "tan", "brown", "dark", "deep"]), "manCloth": _arr(["nude", "jeanszip", "jeansdown", "pantsdown", "underwear", "boxers", "briefs", "jock", "tee", "shirtopen", "suit", "sweats", "shorts", "robe", "towel", "hoodie", "tank", "belt", "cargo", "leather", "track", "socks", "apron", "raincoat", "uniform", "wettee", "coat", "tie"]), "fAge": _arr(["18", "20", "25", "30", "40", "50", "60", "70", "80", "90"]), "relate": _arr(["strangers", "couple", "married", "ex", "dad", "mom", "brother", "sister"]), "manLen": _arr(["tiny", "short", "average", "long", "verylong"]), "manGirth": _arr(["thin", "slim", "average", "thick", "enormous"]), "inLook": _arr(["cam", "him", "down", "shut", "side", "body"]), "teLook": _arr(["cam", "him", "down", "shut", "side", "back", "body"]), "brLook": _arr(["cam", "him", "cock", "down", "shut", "side", "body"]), "sxLook": _arr(["cam", "him", "down", "shut", "side", "back", "body"]), "cuLook": _arr(["cam", "him", "cock", "down", "shut", "side"]), "cuQty": _arr(["drops", "little", "normal", "heavy", "huge", "gallons"]), "cuFinish": _arr(["pulse", "leak", "dribble", "ropes", "spray"]), "stylePack": _arr(["home", "set", "selfie", "sec", "webcam", "mirror", "nightcam", "camcorder", "vertical", "cinematic", "bodycam", "gif", "interview", "flash", "hidden"]), "sceneFormat": _arr(["interview", "bet", "stuck", "robbed", "webcam", "walkin", "makeup", "firstdeal", "cuck", "blackmail"]), "m2Do": _arr(["watch", "holdhair", "holdhips", "cockface", "shoulder", "beside", "guidehead", "off"]), "f2Do": _arr(["watch", "holdbreast", "holdhand", "kisscheek", "kneelbeside", "help", "off"]), "fBreast": _arr(["flat", "small", "medium", "large", "huge"]), "fHeight": _arr(["tiny", "short", "average", "tall", "giant"]), "fFrame": _arr(["petite", "slim", "average", "thick", "fat", "obese"]), "fAss": _arr(["flat", "small", "round", "big", "huge"]), "inRH": _arr(["none", "hip", "waist", "ass", "breast", "thigh", "head", "hair", "face", "shoulder", "back", "cock", "surface"]), "inLH": _arr(["none", "hip", "waist", "ass", "breast", "thigh", "head", "hair", "face", "shoulder", "back", "cock", "surface"]), "teRH": _arr(["none", "hip", "waist", "ass", "breast", "thigh", "head", "hair", "face", "shoulder", "back", "cock", "surface"]), "teLH": _arr(["none", "hip", "waist", "ass", "breast", "thigh", "head", "hair", "face", "shoulder", "back", "cock", "surface"]), "bjRH": _arr(["none", "hip", "waist", "ass", "breast", "thigh", "head", "hair", "face", "shoulder", "back", "cock", "surface"]), "bjLH": _arr(["none", "hip", "waist", "ass", "breast", "thigh", "head", "hair", "face", "shoulder", "back", "cock", "surface"]), "brRH": _arr(["none", "hip", "waist", "ass", "breast", "thigh", "head", "hair", "face", "shoulder", "back", "cock", "surface"]), "brLH": _arr(["none", "hip", "waist", "ass", "breast", "thigh", "head", "hair", "face", "shoulder", "back", "cock", "surface"]), "sxRH": _arr(["none", "hip", "waist", "ass", "breast", "thigh", "head", "hair", "face", "shoulder", "back", "cock", "surface"]), "sxLH": _arr(["none", "hip", "waist", "ass", "breast", "thigh", "head", "hair", "face", "shoulder", "back", "cock", "surface"]), "cuRH": _arr(["none", "hip", "waist", "ass", "breast", "thigh", "head", "hair", "face", "shoulder", "back", "cock", "surface"]), "cuLH": _arr(["none", "hip", "waist", "ass", "breast", "thigh", "head", "hair", "face", "shoulder", "back", "cock", "surface"]), "inDist": _arr(["ecu", "cu", "mcu", "ms", "loose", "macro"]), "teDist": _arr(["ecu", "cu", "mcu", "ms", "loose", "macro"]), "hjDist": _arr(["ecu", "cu", "mcu", "ms", "loose", "macro"]), "bjDist": _arr(["ecu", "cu", "mcu", "ms", "loose", "macro"]), "brDist": _arr(["ecu", "cu", "mcu", "ms", "loose", "macro"]), "sxDist": _arr(["ecu", "cu", "mcu", "ms", "loose", "macro"]), "cuDist": _arr(["ecu", "cu", "mcu", "ms", "loose", "macro"]), "inHeight": _arr(["floor", "hip", "chest", "eye", "above"]), "teHeight": _arr(["floor", "hip", "chest", "eye", "above"]), "hjHeight": _arr(["floor", "hip", "chest", "eye", "above"]), "bjHeight": _arr(["floor", "hip", "chest", "eye", "above"]), "brHeight": _arr(["floor", "hip", "chest", "eye", "above"]), "sxHeight": _arr(["floor", "hip", "chest", "eye", "above"]), "cuHeight": _arr(["floor", "hip", "chest", "eye", "above"]), "inAngle": _arr(["front", "profile", "3q", "3qrear", "behind", "ots", "ots2", "between", "lowup", "highdown", "worm", "bird", "hip", "dutch", "throughlegs", "pov"]), "teAngle": _arr(["front", "profile", "3q", "3qrear", "behind", "ots", "ots2", "between", "lowup", "highdown", "worm", "bird", "hip", "dutch", "throughlegs", "pov"]), "hjAngle": _arr(["front", "profile", "3q", "3qrear", "behind", "ots", "ots2", "between", "lowup", "highdown", "worm", "bird", "hip", "dutch", "throughlegs", "pov"]), "bjAngle": _arr(["front", "profile", "3q", "3qrear", "behind", "ots", "ots2", "between", "lowup", "highdown", "worm", "bird", "hip", "dutch", "throughlegs", "pov"]), "brAngle": _arr(["front", "profile", "3q", "3qrear", "behind", "ots", "ots2", "between", "lowup", "highdown", "worm", "bird", "hip", "dutch", "throughlegs", "pov"]), "sxAngle": _arr(["front", "profile", "3q", "3qrear", "behind", "ots", "ots2", "between", "lowup", "highdown", "worm", "bird", "hip", "dutch", "throughlegs", "pov"]), "cuAngle": _arr(["front", "profile", "3q", "3qrear", "behind", "ots", "ots2", "between", "lowup", "highdown", "worm", "bird", "hip", "dutch", "throughlegs", "pov"]), "inMove": _arr(["static", "push", "pull", "arc", "orbit", "pan", "tilt", "truck", "boom", "rise", "drop", "rack", "follow", "creep", "peek", "hand", "shake"]), "teMove": _arr(["static", "push", "pull", "arc", "orbit", "pan", "tilt", "truck", "boom", "rise", "drop", "rack", "follow", "creep", "peek", "hand", "shake"]), "hjMove": _arr(["static", "push", "pull", "arc", "orbit", "pan", "tilt", "truck", "boom", "rise", "drop", "rack", "follow", "creep", "peek", "hand", "shake"]), "bjMove": _arr(["static", "push", "pull", "arc", "orbit", "pan", "tilt", "truck", "boom", "rise", "drop", "rack", "follow", "creep", "peek", "hand", "shake"]), "brMove": _arr(["static", "push", "pull", "arc", "orbit", "pan", "tilt", "truck", "boom", "rise", "drop", "rack", "follow", "creep", "peek", "hand", "shake"]), "sxMove": _arr(["static", "push", "pull", "arc", "orbit", "pan", "tilt", "truck", "boom", "rise", "drop", "rack", "follow", "creep", "peek", "hand", "shake"]), "cuMove": _arr(["static", "push", "pull", "arc", "orbit", "pan", "tilt", "truck", "boom", "rise", "drop", "rack", "follow", "creep", "peek", "hand", "shake"]), "inSpeed": _arr(["vslow", "slow", "medium", "fast", "vfast", "absurd"]), "teSpeed": _arr(["vslow", "slow", "medium", "fast", "vfast", "absurd"]), "hjSpeed": _arr(["vslow", "slow", "medium", "fast", "vfast", "absurd"]), "bjSpeed": _arr(["vslow", "slow", "medium", "fast", "vfast", "absurd"]), "brSpeed": _arr(["vslow", "slow", "medium", "fast", "vfast", "absurd"]), "sxSpeed": _arr(["vslow", "slow", "medium", "fast", "vfast", "absurd"]), "cuSpeed": _arr(["vslow", "slow", "medium", "fast", "vfast", "absurd"])})

def anyOf(v=None, pool=None):
    return ((pick(pool)) if ((((not (v))) or (_eq(v, "any")))) else (v))

def applyFormat(cfg=None):
    if (not (cfg)):
        return cfg
    key = _get(cfg, "sceneFormat")
    if _eq(key, "any"):
        key = pick(_keys(FORMAT))
    if (((((not (key))) or (_eq(key, "off")))) or ((not (_get(FORMAT, key))))):
        _set(cfg, "sceneFormat", ((key) if (((key) and (_neq(key, "any")))) else ("off")))
        return cfg
    _set(cfg, "sceneFormat", key)
    f = _get(FORMAT, key)
    if (((((((not (_get(cfg, "talkTrack")))) or (_eq(_get(cfg, "talkTrack"), "any")))) and (_get(f, "talk")))) and (_neq(_get(f, "talk"), "off"))):
        _set(cfg, "talkTrack", _get(f, "talk"))
    if (((((not (_get(cfg, "mood")))) or (_eq(_get(cfg, "mood"), "any")))) and (_get(f, "mood"))):
        _set(cfg, "mood", _get(f, "mood"))
    return cfg

def formatBeat(id=None, cfg=None):
    pack = _get(FORMAT, ((((cfg) and (_get(cfg, "sceneFormat")))) or ("")))
    if (not (pack)):
        return ""
    slot = _get(_obj({"introF": "intro", "teaseF": "tease", "hj": "hj", "bj": "bj", "titfuck": "breast", "breastplay": "breast", "piv": "sex", "anal": "sex", "cumF": "cum"}), id)
    line = ((slot) and (_get(pack, slot)))
    return ((_tmpl(["FORMAT ", _get(pack, "label"), ". ", line, " "])) if (line) else (""))

def resolveAnys(cfg=None):
    o = _obj({**_spread(cfg)})
    skip = _obj({"stylePack": 1, "sceneFormat": 1, "talkTrack": 1, "distAll": 1, "heightAll": 1})
    for k in _keys(POOL):
        if (not (_get(skip, k))):
            _set(o, k, anyOf(_get(cfg, k), _get(POOL, k)))
    return o

def resolveKey(val=None, dict=None):
    if _eq(val, "any"):
        keys = _arr([k for k in (_keys(dict)) if _neq(k, "asref")])
        return pick(keys)
    return val

def T():
    return (not ((not (((_get(S, "cfg")) and (_get(_get(S, "cfg"), "toys")))))))

def hasP(s=None):
    return any(_get(x, "p") for x in (s))

def hasV(s=None):
    return any(_get(x, "v") for x in (s))

def hasB(s=None):
    return any(_get(x, "b") for x in (s))

def countP(s=None):
    return _len(_arr([x for x in (s) if _get(x, "p")]))

def countV(s=None):
    return _len(_arr([x for x in (s) if _get(x, "v")]))

def band(v=None):
    return ((pick(_arr(["soft", "mid", "hard", "raw"]))) if (_eq(v, "any")) else (v))

def distKey(v=None, focus=None):
    if _eq(focus, "full"):
        return (("loose") if (_eq(v, "any")) else (v))
    if _eq(focus, "connect"):
        return ((pick(_arr(["macro", "ecu", "cu"]))) if (_eq(v, "any")) else (v))
    return ((pick(_arr(["macro", "ecu", "cu", "mcu", "ms", "loose"]))) if (_eq(v, "any")) else (v))

S = _obj({"cfg": None, "scene": None, "shots": _arr([])})

def readCast():
    if _neq(_get(cast, "value"), "custom"):
        return _arr([_obj({"id": _add("S", _add(i, 1)), "img": _add("Image ", _add(i, 1)), "who": _get(row, 0), "pr": _get(row, 1), "p": (not ((not (_get(row, 2))))), "v": (not ((not (_get(row, 3))))), "b": (not ((not (_get(row, 4)))))}) for i, row in _enumerate(_get(PRESET, _get(cast, "value")))])
    n = _num(_get(customN, "value"))
    out = _arr([])
    for i in _range(0, n):
        _push(out, _obj({"id": _add("S", _add(i, 1)), "img": _add("Image ", _add(i, 1)), "who": _trim(((_get(_get(document, "getElementById")(_add("lab", i)), "value")) or (_add("subject ", _add(i, 1))))), "pr": _get(_get(document, "getElementById")(_add("pr", i)), "value"), "p": _get(_get(document, "getElementById")(_add("p", i)), "checked"), "v": _get(_get(document, "getElementById")(_add("v", i)), "checked"), "b": _get(_get(document, "getElementById")(_add("b", i)), "checked")}))
    if (not (any(((_get(x, "p")) or (_get(x, "v"))) for x in (out)))):
        _set(_get(out, 0), "v", True)
    return out

def gv(id=None, d=None):
    e = _get(document, "getElementById")(id)
    return ((_get(e, "value")) if (e) else ((("") if (_eq(d, None)) else (d))))

def gc(id=None):
    e = _get(document, "getElementById")(id)
    return (not ((not (((e) and (_get(e, "checked")))))))

def bypassPairs():
    return _arr([_arr(["useInBypass", "inBypassText"]), _arr(["useTeBypass", "teBypassText"]), _arr(["useHjBypass", "hjBypassText"]), _arr(["useBjBypass", "bjBypassText"]), _arr(["useBrBypass", "brBypassText"]), _arr(["useSxBypass", "sxBypassText"]), _arr(["useCuBypass", "cuBypassText"])])

def syncBypassCfg(cfg=None):
    o = ((((cfg) or (_get(S, "cfg")))) or (_obj({})))
    for u, t in bypassPairs():
        _set(o, u, gc(u))
        _set(o, t, _str(((gv(t, "")) or (""))))
    if _get(S, "cfg"):
        _set(S, "cfg", o)
    return o

def cfgNow():
    return _obj({"mode": gv("mode", "seq"), "seqN": 3, "arc": "hold", "family": "any", "posLock": "any", "phase": "any", "intensity": "any", "drive": "any", "dist": "any", "focus": "any", "finish": "any", "clothes": gv("clothes", "asref"), "screen": "any", "frameWho": gv("frameWho", "all"), "dur": gv("dur", "10"), "place": gv("place", "asref"), "placeLight": gv("placeLight", "asref"), "clothMess": gv("clothMess", "asref"), "camHeight": "any", "camAngle": "any", "camMove": "any", "camSpeed": "any", "camStab": "any", "camLens": "any", "camFollow": "any", "audio": _eq(gv("audio", "on"), "on"), "lockStatic": False, "pov": False, "stylePack": gv("stylePack", "off"), "sceneFormat": gv("sceneFormat", "off"), "talkTrack": gv("talkTrack", "off"), "artifactFix": gv("artifactFix", "light"), "cutMode": gv("cutMode", "flow"), "allShot1": gc("allShot1"), "distAll": gv("distAll", "off"), "heightAll": gv("heightAll", "off"), "m2Do": gv("m2Do", "auto"), "f2Do": gv("f2Do", "auto"), "kiss": False, "hands": True, "spit": True, "gag": False, "rough": False, "toys": gc("toys"), "talk": False, "usePeople": ((gc("usePeople")) or ((not (_get(document, "getElementById")("usePeople"))))), "useCloth": ((gc("useCloth")) or ((not (_get(document, "getElementById")("useCloth"))))), "usePlace": gc("usePlace"), "useCam": (not (gc("noCam"))), "lockLight": gc("lockLight"), "useIntro": gc("useIntro"), "useTease": gc("useTease"), "useHj": gc("useHj"), "useBj": gc("useBj"), "useBreast": gc("useBreast"), "useSex": gc("useSex"), "useCum": gc("useCum"), "forceIntro": gc("forceIntro"), "forceTease": gc("forceTease"), "forceHj": gc("forceHj"), "forceBj": gc("forceBj"), "forceBreast": gc("forceBreast"), "forceSex": gc("forceSex"), "forceCum": gc("forceCum"), "useMood": gc("useFem"), "useFem": gc("useFem"), "fClothed": ((gc("fClothed")) if (_get(document, "getElementById")("fClothed")) else (True)), "fBreast": gv("fBreast", "asref"), "fHeight": gv("fHeight", "asref"), "fFrame": gv("fFrame", "asref"), "fAss": gv("fAss", "asref"), "useMan": gc("useMan"), "hideManFace": gc("hideManFace"), "manLook": gv("manLook", "any"), "manBody": gv("manBody", "any"), "manMood": gv("manMood", "any"), "manAge": gv("manAge", "asref"), "manSkin": gv("manSkin", "asref"), "manCloth": gv("manCloth", "asref"), "fAge": gv("fAge", "asref"), "relate": gv("relate", "off"), "contEnter": gc("contEnter"), "firstFrame": _str(((gv("firstFrame", "")) or (""))), "useShotFix": gc("useShotFix"), "shotFixText": gv("shotFixText", ""), "useInBypass": gc("useInBypass"), "inBypassText": gv("inBypassText", ""), "useTeBypass": gc("useTeBypass"), "teBypassText": gv("teBypassText", ""), "useHjBypass": gc("useHjBypass"), "hjBypassText": gv("hjBypassText", ""), "useBjBypass": gc("useBjBypass"), "bjBypassText": gv("bjBypassText", ""), "useBrBypass": gc("useBrBypass"), "brBypassText": gv("brBypassText", ""), "useSxBypass": gc("useSxBypass"), "sxBypassText": gv("sxBypassText", ""), "useCuBypass": gc("useCuBypass"), "cuBypassText": gv("cuBypassText", ""), "useMeme": gc("useMeme"), "memes": _arr([_obj({"on": gc(_add("memeOn", i)), "text": ((_get(((_get(document, "getElementById")(_add("memeText", i))) or (_obj({}))), "value")) or ("")), "pos": gv(_add("memePos", i), "top"), "fill": gv(_add("memeFill", i), "#ffffff"), "stroke": gv(_add("memeStroke", i), "#000000"), "at": _num(((_get(((_get(document, "getElementById")(_add("memeAt", i))) or (_obj({}))), "value")) or (0)))}) for i in (_arr([0, 1, 2, 3]))]), "manLen": gv("manLen", "asref"), "manGirth": gv("manGirth", "asref"), "mood": gv("mood", "calm"), "inFace": gv("inFace", "off"), "teFace": gv("teFace", "off"), "hjFace": gv("hjFace", "off"), "bjFace": gv("bjFace", "off"), "brFace": gv("brFace", "off"), "sxFace": gv("sxFace", "off"), "cuFace": gv("cuFace", "off"), "bjLook": gv("bjLook", "up"), "bjWet": gv("bjWet", "wet"), "bjTempo": gv("bjTempo", "even"), "bjHands": gv("bjHands", "base"), "cuQty": gv("cuQty", "any"), "cuFinish": gv("cuFinish", "any"), "inRH": gv("inRH", "off"), "inLH": gv("inLH", "off"), "teRH": gv("teRH", "off"), "teLH": gv("teLH", "off"), "bjRH": gv("bjRH", "off"), "bjLH": gv("bjLH", "off"), "brRH": gv("brRH", "off"), "brLH": gv("brLH", "off"), "sxRH": gv("sxRH", "off"), "sxLH": gv("sxLH", "off"), "cuRH": gv("cuRH", "off"), "cuLH": gv("cuLH", "off"), "cumWhere": gv("cumWhere", "undef"), "useTime": ((gc("useTime")) or ((not (_get(document, "getElementById")("useTime"))))), "introDo": gv("introDo", "undef"), "teaseDo": gv("teaseDo", "undef"), "hjPos": gv("hjPos", "undef"), "hjGrip": gv("hjGrip", "any"), "hjTempo": gv("hjTempo", "any"), "hjLook": gv("hjLook", "any"), "hjExp": gv("hjExp", "off"), "bjExp": gv("bjExp", "off"), "brExp": gv("brExp", "off"), "sxExp": gv("sxExp", "off"), "hjRH": gv("hjRH", "off"), "hjLH": gv("hjLH", "off"), "bjPos": gv("bjPos", "undef"), "bjDepth": gv("bjDepth", "half"), "brKind": gv("brKind", "undef"), "sxKind": gv("sxKind", "vaginal"), "sxPos": gv("sxPos", "undef"), "sxBounce": gv("sxBounce", "any")})

def compatible(act=None, subs=None, cfg=None):
    if ((_get(act, "min")) and (((_len(subs)) < (_get(act, "min"))))):
        return False
    if ((_get(act, "max")) and (((_len(subs)) > (_get(act, "max"))))):
        return False
    if ((_includes(_get(act, "fam"), "group")) and (((_len(subs)) < (3)))):
        return False
    if (not (_get(act, "need")(subs))):
        return False
    if ((_neq(_get(cfg, "family"), "any")) and ((not (_includes(_get(act, "fam"), _get(cfg, "family")))))):
        return False
    return True

def pickAct(subs=None, cfg=None, preferIds=None):
    pool = _arr([a for a in (ACTS) if compatible(a, subs, cfg)])
    if (not (_len(pool))):
        pool = _arr([a for a in (ACTS) if compatible(a, subs, _obj({**_spread(cfg), "family": "any"}))])
    if ((preferIds) and (_len(preferIds))):
        hit = _arr([a for a in (pool) if _includes(preferIds, _get(a, "id"))])
        if _len(hit):
            pool = hit
    return pick(pool)

def posLine(act=None, posLock=None):
    key = _get(act, "pos")
    oral = _arr(["bj", "cunn", "rim", "hj", "twoOnOneOral"])
    if _includes(oral, _get(act, "id")):
        key = "oralpos"
    else:
        if ((((_neq(posLock, "any")) and (_get(POS, posLock)))) and (_neq(posLock, "oralpos"))):
            key = posLock
    if ((_eq(_get(act, "id"), "titfuck")) or (_eq(_get(act, "id"), "breastplay"))):
        key = "breastpos"
    if _includes(_arr(["soloF", "mirrorF", "showcaseF", "undressF", "bendF"]), _get(act, "id")):
        key = "solo"
    if ((((_includes(_get(act, "fam"), "group")) and (_eq(posLock, "any")))) and ((not (_includes(oral, _get(act, "id")))))):
        key = (("grouppos") if (((_random()) < (0.55))) else (key))
    return _obj({"key": key, "line": pick(((_get(POS, key)) or (_get(POS, "missionary"))))})

HEIGHT = _obj({"floor": "camera height on the surface plane", "hip": "camera at hip height", "chest": "camera at chest height", "eye": "camera at eye level", "above": "camera above the bodies looking down", "overhead": "true overhead, looking straight down"})

ANGLELOCK = _obj({"front": "straight-on front angle", "profile": "true 90° profile", "3q": "three-quarter front angle", "3qrear": "three-quarter rear angle", "ots": "over-the-shoulder from body A", "ots2": "over-the-shoulder from her, looking at him", "ots-g": "over-the-shoulder from body A", "ots-r": "over-the-shoulder from body B", "behind": "from behind the hips", "between": "between the two bodies, center of frame", "lowup": "low angle looking up the body", "highdown": "high angle looking down the torso", "worm": "worm's-eye from below looking up the bodies", "bird": "bird's-eye looking straight down", "hip": "hip-height true side angle", "dutch": "slight dutch tilt, horizon a few degrees off", "throughlegs": "camera shoots through the gap of the thighs", "pov": "point of view, first person, looking through these eyes at the other body"})

MOVELOCK = _obj({"static": "locked-off static, only bodies move", "push": "slow push-in toward the faces", "pull": "slow pull-out that reveals more body, keep the same backdrop", "arc": "slow 25° arc around the hips, distance locked", "orbit": "slow orbit around the two bodies, stay close, keep the same backdrop", "pan": "slow pan across the bodies, horizon level", "tilt": "tilt between the face and the torso, then hold", "truck": "slow truck a few inches left or right, horizon level", "boom": "boom along the body, small travel", "rise": "rise along the body from hips to face", "drop": "drop along the body from face to hips", "rack": "rack focus between face and torso", "follow": "camera follows the body motion, small travel, no whip", "creep": "slow creep in a few inches, no cut", "peek": "peek out from behind a shoulder into the act", "hand": "controlled handheld, no whip", "shake": "dirty handheld, slight shake, no whip"})

SPEED = _obj({"vslow": "camera speed very slow, almost crawling", "veryslow": "camera speed very slow, almost crawling", "slow": "camera speed slow", "medium": "camera speed medium, even", "fast": "camera speed fast", "vfast": "camera speed very fast", "absurd": "camera speed absurdly fast, whip-quick"})

STAB = _obj({"locked": "tripod-still", "micro": "micro-sway only", "hand": "controlled handheld", "dirty": "dirty handheld, slight shake"})

LENS = _obj({"tight": "tight long-lens compression", "normal": "normal lens, natural scale", "wide": "wide enough to read the bodies, keep the same backdrop"})

FOLLOW = _obj({"join": "keep the two bodies centered", "face": "keep the face readable", "hips": "keep the hips readable", "both": "keep face and torso both in frame"})

def camera(cfg=None, bandName=None):
    pack = ((_get(STYLE, _get(cfg, "stylePack"))) if (((((_get(cfg, "stylePack")) and (_neq(_get(cfg, "stylePack"), "off")))) and (_neq(_get(cfg, "stylePack"), "any")))) else (None))
    if pack:
        i = _max(0, ((_num(_get(cfg, "shotI"))) or (0)))
        beat = ((((_get(pack, "perShot")) and (_get(_get(pack, "perShot"), _min(i, ((_len(_get(pack, "perShot"))) - (1))))))) or (_obj({})))
        return _obj({"d": ((((_get(beat, "d")) or (_get(pack, "d")))) or ("mcu")), "framing": ((_get(beat, "framing")) or (_get(pack, "framing"))), "ang": ((_get(beat, "ang")) or (_get(pack, "ang"))), "move": ((_get(beat, "move")) or (_get(pack, "move"))), "speed": ((((_get(beat, "speed")) or (_get(pack, "speed")))) or ("camera speed slow")), "stab": ((_get(beat, "stab")) or (_get(pack, "stab"))), "lens": None, "follow": (("keep the female as the subject of this setup") if (_get(pack, "perShot")) else ("keep the female in frame at the same distance")), "pov": (not ((not (_get(pack, "pov"))))), "style": _get(pack, "cam"), "lock": ((((_get(beat, "lock")) or (_get(pack, "lock")))) or ("")), "join": ((_get(beat, "join")) or (""))})
    d = distKey(_get(cfg, "dist"), _get(cfg, "focus"))
    framing = pick(((_get(DIST, d)) or (_get(DIST, "cu"))))
    if _eq(_get(cfg, "focus"), "face"):
        framing = "close on faces, bodies still in the lower third"
    if _eq(_get(cfg, "focus"), "breast"):
        framing = "chest in the plane of focus"
    if _eq(_get(cfg, "focus"), "ass"):
        framing = "from behind or three-quarter rear on the back and hips"
    if _eq(_get(cfg, "focus"), "connect"):
        framing = pick(_get(DIST, (("ecu") if (_eq(d, "loose")) else (d))))
    ang = ((((_get(ANGLELOCK, _get(cfg, "camAngle"))) or (pick(_values(ANGLELOCK))))) if (((_get(cfg, "camAngle")) and (_neq(_get(cfg, "camAngle"), "any")))) else (pick(_values(ANGLELOCK))))
    if _eq(_get(cfg, "camAngle"), "pov"):
        framing = pick(POV)
        ang = _get(ANGLELOCK, "pov")
    if ((((_get(cfg, "camHeight")) and (_neq(_get(cfg, "camHeight"), "any")))) and (_neq(_get(cfg, "camAngle"), "pov"))):
        ang = _add(_add(_get(HEIGHT, _get(cfg, "camHeight")), ", "), ang)
    else:
        if (((((not (_get(cfg, "camHeight")))) or (_eq(_get(cfg, "camHeight"), "any")))) and (_neq(_get(cfg, "camAngle"), "pov"))):
            ang = _add(_add(pick(_values(HEIGHT)), ", "), ang)
    move = None
    if _get(cfg, "lockStatic"):
        move = _get(MOVELOCK, "static")
    else:
        if ((_get(cfg, "camMove")) and (_neq(_get(cfg, "camMove"), "any"))):
            move = ((_get(MOVELOCK, _get(cfg, "camMove"))) or (pick(_values(MOVELOCK))))
        else:
            move = pick(_values(MOVELOCK))
    if ((((_get(cfg, "pov")) and (_neq(_get(cfg, "camAngle"), "pov")))) and (((_random()) < (0.28)))):
        framing = pick(POV)
        ang = _get(ANGLELOCK, "pov")
    speed = ((_get(SPEED, _get(cfg, "camSpeed"))) if (((_get(cfg, "camSpeed")) and (_neq(_get(cfg, "camSpeed"), "any")))) else (pick(_values(SPEED))))
    stab = ((_get(STAB, _get(cfg, "camStab"))) if (((_get(cfg, "camStab")) and (_neq(_get(cfg, "camStab"), "any")))) else (None))
    lens = ((_get(LENS, _get(cfg, "camLens"))) if (((_get(cfg, "camLens")) and (_neq(_get(cfg, "camLens"), "any")))) else (None))
    follow = ((_get(FOLLOW, _get(cfg, "camFollow"))) if (((_get(cfg, "camFollow")) and (_neq(_get(cfg, "camFollow"), "any")))) else (None))
    isPov = ((_eq(_get(cfg, "camAngle"), "pov")) or (_test(_R("point of view|first person", "i"), ((ang) or ("")))))
    return _obj({"d": d, "framing": framing, "ang": ang, "move": move, "speed": speed, "stab": stab, "lens": lens, "follow": follow, "pov": isPov, "style": ""})

def stageCam(prefix=None, cfg=None, shotI=None):
    if gc(_add(prefix, "CamRef")):
        return _obj({"d": "asref", "framing": "same distance as <Picture 1>. Same crop size. Do not push in. Do not pull out. Do not go wider.", "ang": "same camera angle as <Picture 1>. Same height. Same side. Do not orbit. Do not flip to a new view.", "move": "locked-off static, only bodies move", "speed": "camera speed very slow", "stab": "same stability as Picture 1", "lens": None, "follow": "keep the Picture 1 crop", "pov": False, "style": "", "lock": "CAMERA FROM PICTURE 1. No new distance. No new angle. Hold the reference frame.", "refLock": True, "join": ""})
    dist = ((_get(cfg, "distAll")) if (((_get(cfg, "distAll")) and (_neq(_get(cfg, "distAll"), "off")))) else (gv(_add(prefix, "Dist"), "any")))
    height = ((_get(cfg, "heightAll")) if (((_get(cfg, "heightAll")) and (_neq(_get(cfg, "heightAll"), "off")))) else (gv(_add(prefix, "Height"), "any")))
    if _eq(dist, "any"):
        dist = pick(_get(POOL, "inDist"))
    if _eq(height, "any"):
        height = pick(_get(POOL, "inHeight"))
    ang = gv(_add(prefix, "Angle"), "any")
    mv = gv(_add(prefix, "Move"), "any")
    sp = gv(_add(prefix, "Speed"), "any")
    if _eq(ang, "any"):
        ang = pick(_get(POOL, "inAngle"))
    if _eq(mv, "any"):
        mv = pick(_get(POOL, "inMove"))
    if _eq(sp, "any"):
        sp = pick(_get(POOL, "inSpeed"))
    return camera(_obj({**_spread(cfg), "shotI": ((shotI) or (0)), "stylePack": (("off") if (_eq(_get(cfg, "stylePack"), "any")) else (_get(cfg, "stylePack"))), "dist": dist, "camHeight": height, "camAngle": ang, "camMove": mv, "camSpeed": sp, "lockStatic": gc(_add(prefix, "Lock")), "focus": "any", "camStab": pick(_keys(STAB)), "camLens": pick(_keys(LENS)), "camFollow": pick(_keys(FOLLOW)), "pov": False}), "mid")

def enabledStages(cfg=None):
    if ((_get(S, "forceStages")) and (_len(_get(S, "forceStages")))):
        return _slice(_get(S, "forceStages"))
    out = _arr([])
    if _get(cfg, "useIntro"):
        _push(out, "intro")
    if _get(cfg, "useTease"):
        _push(out, "tease")
    if _get(cfg, "useHj"):
        _push(out, "hj")
    if _get(cfg, "useBj"):
        _push(out, "bj")
    if _get(cfg, "useBreast"):
        _push(out, "breast")
    if _get(cfg, "useSex"):
        _push(out, "sex")
    if _get(cfg, "useCum"):
        _push(out, "cum")
    if (not (_len(out))):
        _push(out, "intro")
    return out

def actForStage(stage=None, subs=None, cfg=None):
    if _eq(stage, "intro"):
        return _obj({"id": "introF", "title": "intro", "fam": _arr(["solo"]), "pos": "solo", "start": _obj({"mid": _arr(["looks"])}), "act": _obj({"mid": _arr(["looks"])})})
    if _eq(stage, "tease"):
        return _obj({"id": "teaseF", "title": "tease", "fam": _arr(["solo"]), "pos": "solo", "start": _obj({"mid": _arr(["tease"])}), "act": _obj({"mid": _arr(["tease"])})})
    if _eq(stage, "hj"):
        return _obj({"id": "hj", "title": "handjob", "fam": _arr(["hands"]), "pos": "seated", "start": _obj({"mid": _arr(["hj"])}), "act": _obj({"mid": _arr(["hj"])})})
    if _eq(stage, "bj"):
        return _obj({"id": "bj", "title": "blowjob", "fam": _arr(["oral"]), "pos": "oralpos", "start": _obj({"mid": _arr(["bj"])}), "act": _obj({"mid": _arr(["bj"])})})
    if _eq(stage, "breast"):
        tit = _arr(["titfuck", "reverse", "under", "spit", "slaphead", "presswalk", "oil", "sideboob"])
        return _obj({"id": (("titfuck") if (_includes(tit, _get(cfg, "brKind"))) else ("breastplay")), "title": "breastjob", "fam": _arr(["breast"]), "pos": "breastpos", "start": _obj({"mid": _arr(["br"])}), "act": _obj({"mid": _arr(["br"])})})
    if _eq(stage, "sex"):
        return _obj({"id": (("anal") if (_eq(_get(cfg, "sxKind"), "anal")) else ("piv")), "title": (("anal") if (_eq(_get(cfg, "sxKind"), "anal")) else ("vaginal sex")), "fam": _arr([(("anal") if (_eq(_get(cfg, "sxKind"), "anal")) else ("vaginal"))]), "pos": ((_get(cfg, "sxPos")) or ("missionary")), "start": _obj({"mid": _arr(["sex"])}), "act": _obj({"mid": _arr(["sex"])})})
    if _eq(stage, "cum"):
        return _obj({"id": "cumF", "title": "cum", "fam": _arr(["mixed"]), "pos": "oralpos", "start": _obj({"mid": _arr(["comes"])}), "act": _obj({"mid": _arr(["comes"])})})
    return pickAct(subs, cfg)

def posForStage(stage=None, act=None, cfg=None):
    if ((_eq(stage, "intro")) or (_eq(stage, "tease"))):
        if ((((_eq(stage, "intro")) and ((((not (_get(cfg, "introDo")))) or (_eq(_get(cfg, "introDo"), "undef")))))) or (((_eq(stage, "tease")) and ((((not (_get(cfg, "teaseDo")))) or (_eq(_get(cfg, "teaseDo"), "undef"))))))):
            return _obj({"key": "solo", "line": ""})
        return _obj({"key": "solo", "line": (("standing or sitting, SFW, facing camera") if (_eq(stage, "intro")) else ("standing, teasing clothes, no sex"))})
    if _eq(stage, "hj"):
        if (((not (_get(cfg, "hjPos")))) or (_eq(_get(cfg, "hjPos"), "undef"))):
            return _obj({"key": "hjpos", "line": ""})
        map = _obj({"kneel": "she kneels at his hips", "lap": "she is beside him, her hand in his lap", "sit": "she sits, he stands", "side": "she is at his hip from the side", "himlie": "he lies back, she over his hips", "stand": "both stand", "between": "she is between his knees", "proneglute": "she lies on her stomach, glutes visible", "behind": "she is behind him and reaches around", "spoon": "they lie spooned, her hand back on him", "sitspread": "he sits, she between his knees", "shestand": "he sits, she stands over his lap", "bothkneel": "both kneel", "shelie": "she lies on her back, he kneels over her", "thighsit": "she sits on his thighs", "fly": "his fly is open, her hand through it", "under": "she is below him while he stands", "overhand": "she faces him and uses an overhand stroke"})
        return _obj({"key": "hjpos", "line": ((_get(map, _get(cfg, "hjPos"))) or (""))})
    if _eq(stage, "bj"):
        if (((not (_get(cfg, "bjPos")))) or (_eq(_get(cfg, "bjPos"), "undef"))):
            return _obj({"key": "oralpos", "line": ""})
        map = _obj({"kneel": "kneeling between the feet, mouth at hip height", "edge": "sitting on the edge, mouth at hip height", "stand": "one standing, one kneeling at the hips", "lap": "head in the lap", "floor": "kneeling on the surface between the feet", "side": "at the side of the hip, mouth on the shaft", "lyingback": "she on her back, head at his hips", "edgehead": "her head off the surface edge, he standing", "himlie": "he lies back, she over his hips", "sitbetween": "he sits, she between his knees", "wall": "he against the backdrop, she kneels", "bededge": "he at the surface edge, she kneels", "allfours": "she on all fours, mouth to his cock", "squat": "she squats in front of him", "sidelie": "both on their sides, her mouth at his cock", "sixty": "69 stack, her mouth on his cock only", "under": "she under him, he stands over her face", "chair": "he sits, she between his knees", "desk": "he sits at a surface, she lower, mouth at his cock", "coucharm": "she leans over a surface edge, mouth at his cock", "table": "she sits on a surface edge, he stands, her mouth at his cock", "reverse": "she faces away from him, head turned back, mouth on his cock", "pronehim": "he lies on his stomach, she at his hip from the side, mouth on his cock", "liftleg": "she kneels, one of her legs lifted or hooked, mouth on his cock", "doublehand": "she kneels, both hands on his shaft, mouth on the head", "betweenlegs": "he sits with his knees open, she on the surface between his legs, mouth on his cock", "standing69": "he lifts her, her mouth on his cock, 69 standing, oral only", "proneglute": "she lies on her stomach. Her glutes are visible behind her. Her mouth is on his cock at her face."})
        return _obj({"key": "oralpos", "line": ((_get(map, _get(cfg, "bjPos"))) or (_get(map, "kneel")))})
    if _eq(stage, "breast"):
        if (((not (_get(cfg, "brKind")))) or (_eq(_get(cfg, "brKind"), "undef"))):
            return _obj({"key": "breastpos", "line": ""})
        return _obj({"key": "breastpos", "line": "she is in front of him, her chest to his torso, her hands on her breasts"})
    if _eq(stage, "sex"):
        if (((not (_get(cfg, "sxPos")))) or (_eq(_get(cfg, "sxPos"), "undef"))):
            return _obj({"key": "held", "line": ""})
        return _obj({"key": ((_get(cfg, "sxPos")) or ("missionary")), "line": ((_get(cfg, "sxPos")) or ("missionary"))})
    if _eq(stage, "cum"):
        return _obj({"key": "oralpos", "line": ""})
    return posLine(act, "any")

def finishLine(cfg=None, subs=None, phaseName=None):
    if ((_eq(_get(cfg, "finish"), "none")) and (_neq(phaseName, "finish"))):
        return "no orgasm beat — end mid-act on a held stroke."
    if ((((((_neq(phaseName, "finish")) and (_neq(_get(cfg, "finish"), "any")))) and (_eq(_get(cfg, "mode"), "seq")))) and (_neq(phaseName, "after"))):
        if _eq(_get(cfg, "finish"), "none"):
            return "no orgasm beat."
    if ((_neq(phaseName, "finish")) and (_eq(_get(cfg, "mode"), "seq"))):
        return "no orgasm yet — hold the act for the next shot."
    key = ((pick(_keys(FINISH))) if (((_eq(_get(cfg, "finish"), "any")) or (_eq(_get(cfg, "finish"), "none")))) else (_get(cfg, "finish")))
    if ((((((((((_eq(key, "creampie")) or (_eq(key, "swallow")))) or (_eq(key, "facial")))) or (_eq(key, "pullout")))) and ((not (hasP(subs)))))) and ((not (_get(cfg, "toys"))))):
        return pick(_get(FINISH, "mutual"))
    return pick(((_get(FINISH, key)) or (_get(FINISH, "mutual"))))

def phaseFor(i=None, n=None, arc=None, userPhase=None):
    if ((_neq(userPhase, "any")) and (_eq(n, 1))):
        return userPhase
    maps = _obj({"build": _arr(["notch", "enter", "mid", "wreck", "finish", "after"]), "oral2sex": _arr(["notch", "enter", "mid", "mid", "finish", "after"]), "hold": _arr(["mid", "mid", "deep", "mid", "wreck", "finish"]), "wreck": _arr(["mid", "deep", "wreck", "wreck", "finish", "after"]), "after": _arr(["mid", "wreck", "finish", "after", "after", "after"]), "stripsex": _arr(["notch", "enter", "mid", "mid", "wreck", "finish"]), "teaseonly": _arr(["notch", "enter", "mid", "mid", "deep", "mid"]), "onehold": _arr(["mid", "mid", "mid", "deep", "mid", "mid"]), "closer": _arr(["mid", "mid", "deep", "deep", "wreck", "finish"]), "facebody": _arr(["notch", "enter", "mid", "deep", "wreck", "finish"]), "mirror": _arr(["notch", "enter", "mid", "deep", "mid", "after"]), "selfie": _arr(["notch", "enter", "mid", "mid", "deep", "after"]), "undress": _arr(["notch", "enter", "mid", "mid", "deep", "after"]), "showcase": _arr(["notch", "enter", "mid", "mid", "deep", "after"])})
    row = ((_get(maps, arc)) or (_get(maps, "build")))
    return _get(row, _min(i, ((_len(row)) - (1))))

def actForArc(arc=None, i=None, subs=None, cfg=None):
    if _eq(arc, "oral2sex"):
        if _eq(i, 0):
            return pickAct(subs, _obj({**_spread(cfg), "family": (("oral") if (_eq(_get(cfg, "family"), "any")) else (_get(cfg, "family")))}), _arr(["bj", "cunn", "rim", "twoOnOneOral"]))
        if _eq(i, 1):
            return pickAct(subs, _obj({**_spread(cfg), "family": (("mixed") if (_eq(_get(cfg, "family"), "any")) else (_get(cfg, "family")))}), _arr(["piv", "anal", "titfuck", "spitroast"]))
        return pickAct(subs, _obj({**_spread(cfg), "family": (("vaginal") if (_eq(_get(cfg, "family"), "any")) else (_get(cfg, "family")))}), _arr(["piv", "anal", "dp", "rideAndSit", "spitroast"]))
    if ((((((_eq(arc, "undress")) or (_eq(arc, "mirror")))) or (_eq(arc, "selfie")))) or (_eq(arc, "showcase"))):
        ids = _obj({"undress": _arr(["undressF"]), "mirror": _arr(["mirrorF"]), "selfie": _arr(["mirrorF", "showcaseF"]), "showcase": _arr(["showcaseF", "bendF"])})
        return pickAct(subs, _obj({**_spread(cfg), "family": "solo"}), _get(ids, arc))
    if _eq(arc, "stripsex"):
        if _eq(i, 0):
            return pickAct(subs, _obj({**_spread(cfg), "family": "solo"}), _arr(["undressF", "showcaseF"]))
        return pickAct(subs, cfg, _arr(["piv", "soloF", "anal", "bj"]))
    return pickAct(subs, cfg)

def bandForPhase(ph=None, base=None):
    if _neq(base, "any"):
        return base
    return ((_get(_obj({"notch": "soft", "enter": "mid", "mid": "mid", "deep": "mid", "wreck": "hard", "finish": "raw", "after": "soft"}), ph)) or ("mid"))

def refBlock(subs=None):
    lines = _arr(["REF SLOTS:"])
    for s in subs:
        bits = _arr([])
        if _get(s, "p"):
            _push(bits, "penis")
        if _get(s, "v"):
            _push(bits, "vulva")
        if _get(s, "b"):
            _push(bits, "breasts")
        _push(lines, _tmpl([_get(s, "img"), " = ", tag(s), " identity, body, hair, skin only (", _get(s, "who"), ", ", _get(s, "pr"), ((_add(", ", _join(bits, "/"))) if (_len(bits)) else ("")), "). Do not copy that image's background. Location stays the reference."]))
    _push(lines, "If a video reference is attached, use it for rhythm only. Do not copy its room, clothes or faces.")
    return _join(lines, "\n")

def driveLine(cfg=None):
    if _eq(_get(cfg, "drive"), "any"):
        return None
    return _get(_obj({"receiver": "the receiving body owns depth and tempo", "giver": "the penetrating or oral-giving body owns the rhythm", "fight": "they fight the rhythm — one wants slower, one wants deeper"}), _get(cfg, "drive"))

def screenLine(cfg=None):
    if _eq(_get(cfg, "screen"), "L"):
        return "SCREEN DIRECTION: giver / top stays on camera left. Do not flip."
    if _eq(_get(cfg, "screen"), "R"):
        return "SCREEN DIRECTION: giver / top stays on camera right. Do not flip."
    return None

def frameLine(cfg=None, subs=None):
    extra = _obj({"bf": "IN FRAME: a boyfriend stands in the same backdrop and watches. He is not male 1. Clothes on. No second sex act. Faces of extras stay generic, not a reference face.", "gf": "IN FRAME: a girlfriend stands in the same backdrop and watches. She is not female 1. Clothes on. No second sex act. Faces of extras stay generic, not a reference face.", "strangerM": "IN FRAME: a stranger male stands in the same backdrop and watches. He is not male 1. Clothes on. No second sex act. Generic face, not a reference.", "strangerF": "IN FRAME: a stranger female stands in the same backdrop and watches. She is not female 1. Clothes on. No second sex act. Generic face, not a reference.", "two": "IN FRAME: two extra people stand in the same backdrop and watch. Clothes on. No second sex act. Generic faces, not reference faces.", "few": "IN FRAME: a few extra people in the same backdrop, mid-ground, watching. Clothes on. No second sex act. Faces soft, not reference faces.", "crowd": "IN FRAME: a crowd in the back of the same backdrop. Soft faces. No extra sex. Do not invent a new backdrop."})
    if _get(extra, _get(cfg, "frameWho")):
        return _get(extra, _get(cfg, "frameWho"))
    if ((_len(subs)) < (3)):
        return None
    if _eq(_get(cfg, "frameWho"), "main"):
        return "IN FRAME: S1 and S2 fully readable. Anyone else only as hands, a chest at the edge, or a mouth at the edge. Do not go wide to fit everyone."
    if _eq(_get(cfg, "frameWho"), "off"):
        return "IN FRAME: main pairing only. Additional subjects are offscreen, implied by a hand or a voice at most."
    return "IN FRAME: all subjects readable without changing the backdrop."

def extraWatchLine(cfg=None):
    map = _obj({"bf": " A boyfriend stands a step back in the same backdrop and watches. He does not join. He is not male 1.", "gf": " A girlfriend stands a step back in the same backdrop and watches. She does not join. She is not female 1.", "strangerM": " A stranger male stands a step back in the same backdrop and watches. He does not join. He is not male 1.", "strangerF": " A stranger female stands a step back in the same backdrop and watches. She does not join. She is not female 1.", "two": " Two extra people stand a step back in the same backdrop and watch. They do not join.", "few": " A few extra people watch from the mid-ground of the same backdrop. They do not join.", "crowd": " A crowd stays in the back of the same backdrop. Soft, out of focus. Nobody from the crowd joins the act."})
    return ((_get(map, ((cfg) and (_get(cfg, "frameWho"))))) or (""))

def ts(sec=None):
    msTotal = _max(0, _round(((sec) * (1000))))
    m = _floor(((msTotal) / (60000)))
    s = _floor(((((msTotal) % (60000))) / (1000)))
    ms = ((msTotal) % (1000))
    return _tmpl([_pad_start(_str(m), 2, "0"), ":", _pad_start(_str(s), 2, "0"), ".", _pad_start(_str(ms), 3, "0")])

def parseStamp(v=None, fb=None):
    raw = _trim(_str(((v) or (""))))
    if (not (raw)):
        return fb
    clock = _match(raw, _R("^(\\d+):(\\d+)(?:\\.(\\d+))?$", ""))
    if clock:
        frac = ((_num(_add("0.", _get(clock, 3)))) if (_get(clock, 3)) else (0))
        return _add(_add(((_num(_get(clock, 1))) * (60)), _num(_get(clock, 2))), frac)
    n = _num(raw)
    return ((fb) if (_is_nan(n)) else (n))

def liveStages():
    map = _obj({"intro": "useIntro", "tease": "useTease", "hj": "useHj", "bj": "useBj", "breast": "useBreast", "sex": "useSex", "cum": "useCum"})
    names = _arr([st for st in (_arr(["intro", "tease", "hj", "bj", "breast", "sex", "cum"])) if gc(_get(map, st))])
    if (not (_len(names))):
        _push(names, "intro")
    if _eq(gv("mode", "seq"), "single"):
        return _slice(names, 0, 1)
    return names

def shotStamp(i=None, n=None, dur=None):
    even = ((0) if (((n) <= (1))) else (((((_num(((dur) or (10)))) * (i))) / (n))))
    el = _get(document, "getElementById")(_add("shotT", i))
    return parseStamp(((el) and (_get(el, "value"))), even)

def tag(sub=None):
    return _tmpl(["<", _replace(_get(sub, "id"), "S", "Subject "), ">"])

def preserve(sub=None, i=None):
    opts = _arr([_tmpl([tag(sub), " fully preserved from ", _get(sub, "img")]), _tmpl([tag(sub), " identity fully preserved, body and hair unchanged from ", _get(sub, "img")]), _tmpl([tag(sub), " fully preserved"])])
    return _get(opts, ((i) % (_len(opts))))

def physics(act=None, bandName=None):
    map = _obj({"bj": _arr(["realistic cock physics: it bends and sits slightly soft, then firms under suction, not a stiff stick", "cheeks hollow on the suck, spit makes the shaft glossy, the cock flexes when the mouth pulls off", "shaft skin slides, the head flares on the outstroke, weighted hang when it leaves the mouth"]), "cunn": _arr(["tongue flattens then points, slick strings between mouth and slit", "labia move with the tongue, not painted on", "jaw works, chin gets wet, clit stays under the tongue"]), "rim": _arr(["spit on the hole, tongue pushing, cheeks and ass moving under the hands"]), "hj": _arr(["the cock bends in the fist, foreskin or shaft skin sliding, head punching the thumb-side"]), "finger": _arr(["fingers disappear and shine on the outstroke, wrist flexes, slick audible"]), "trib": _arr(["wet grind, hips offset, clits and folds sliding not merging into one body"]), "titfuck": _arr(["breasts squeeze and bounce around the shaft, the cock flexes when it pops from the cleavage"]), "breastplay": _arr(["breasts move with breath and hands, nipples tighten, flesh compresses"]), "piv": _arr(["cock flexes on the in-stroke, hips slap, belly and ass move, the shaft shines on the pull-out", "realistic penetration: it bends going in, balls tap, skin ripples"]), "anal": _arr(["hole stretches and grips the pull-out, shaft shiny, ass ripples on the slap"]), "soloM": _arr(["cock flexes in the fist, not a cylinder, head darkens"]), "soloF": _arr(["fingers wet, thighs twitch, stomach tightens"]), "spitroast": _arr(["one cock flexes in the mouth, the other flexes in the hole, the middle body rocks between them"]), "dp": _arr(["two shafts moving on different timings, belly taut, holes gripping"]), "twoOnOneOral": _arr(["two mouths share one wet shaft or one pussy, spit mixing, no fused faces"]), "rideAndSit": _arr(["weight on a face and weight on a cock, both bodies bouncing, flesh compressing"]), "watch": _arr(["the third body stays anatomically separate, a hand or a mouth only where written"])})
    row = ((_get(map, _get(act, "id"))) or (_arr(["bodies stay separate, joints bend, wet skin reads"])))
    return pick(row)

def namePeople(subs=None):
    f = 0
    m = 0
    p = 0
    def _cb1(s, _i):
        nonlocal f, m, p
        name = None
        if _eq(_get(s, "pr"), "she"):
            name = _add("female ", (f := f + 1))
        else:
            if _eq(_get(s, "pr"), "he"):
                name = _add("male ", (m := m + 1))
            else:
                name = _add("person ", (p := p + 1))
        return _obj({**_spread(s), "name": name})
    return _map(subs, _cb1)

def assignRoles(act=None, subs=None):
    P = _arr([s for s in (subs) if _get(s, "p")])
    V = _arr([s for s in (subs) if _get(s, "v")])
    B = _arr([s for s in (subs) if _get(s, "b")])
    not_ = (lambda x: ((_first(s for s in (subs) if _neq(s, x))) or (_get(subs, 0))))
    cock = ((_get(P, 0)) or (None))
    pussy = ((_get(V, 0)) or (None))
    tits = ((_get(B, 0)) or (None))
    mouth = ((not_(cock)) if (cock) else (_get(subs, 0)))
    top = ((cock) or (_get(subs, 0)))
    bottom = ((pussy) or (not_(top)))
    if ((((_eq(_get(act, "id"), "cunn")) or (_eq(_get(act, "id"), "finger")))) or (_eq(_get(act, "id"), "soloF"))):
        bottom = ((pussy) or (_get(subs, 0)))
        top = not_(bottom)
    if _eq(_get(act, "id"), "soloM"):
        top = ((cock) or (_get(subs, 0)))
        bottom = top
    if _eq(_get(act, "id"), "titfuck"):
        bottom = ((tits) or (_get(subs, 0)))
        top = ((cock) or (not_(bottom)))
    if ((_eq(_get(act, "id"), "introF")) or (_eq(_get(act, "id"), "teaseF"))):
        top = ((_first(s for s in (subs) if _eq(_get(s, "pr"), "she"))) or (_get(subs, 0)))
        bottom = top
        mouth = top
    if _eq(_get(act, "id"), "cumF"):
        mouth = ((not_(cock)) if (cock) else (((_first(s for s in (subs) if _eq(_get(s, "pr"), "she"))) or (_get(subs, 0)))))
        top = ((cock) or (_get(subs, 0)))
        bottom = ((pussy) or (mouth))
    extra = _arr([s for s in (subs) if ((((_neq(s, top)) and (_neq(s, bottom)))) and (_neq(s, mouth)))])
    return _obj({"cock": cock, "pussy": pussy, "tits": tits, "mouth": mouth, "top": top, "bottom": bottom, "extra": extra})

def male2Action(w=None, m2=None, m1=None, her=None, doKey=None):
    map = _obj({"watch": _tmpl([" ", _get(w, "s")(m2), " watches. ", _get(w, "p")(m2), " hands stay off the act. Not male 1."]), "holdhair": _tmpl([" ", _get(w, "s")(m2), " has a hand in ", _get(w, "p")(her), " hair. ", _get(w, "s")(m1), " stays the one in the act. Not a second male 1."]), "holdhips": _tmpl([" ", _get(w, "s")(m2), " holds ", _get(w, "p")(her), " hips. ", _get(w, "s")(m1), " stays the one in the act."]), "cockface": _tmpl([" ", _get(w, "p")(m2), " cock is at ", _get(w, "p")(her), " face. ", _get(w, "s")(her), " mouth or hole stays on ", _get(w, "o")(m1), ". No second penetration."]), "shoulder": _tmpl([" ", _get(w, "s")(m2), " holds ", _get(w, "p")(her), " shoulder. ", _get(w, "s")(m1), " stays the one in the act."]), "beside": _tmpl([" ", _get(w, "s")(m2), " stands beside ", _get(w, "o")(m1), ". Different man. He does not copy the act."]), "guidehead": _tmpl([" ", _get(w, "s")(m2), " guides ", _get(w, "p")(her), " head toward ", _get(w, "o")(m1), ". ", _get(w, "s")(m1), " stays the one she works."]), "off": _tmpl([" ", _get(w, "s")(m2), " stays offscreen. Not a second male 1."])})
    return ((_get(map, doKey)) or (""))

def female2Action(w=None, f2=None, f1=None, m1=None, doKey=None):
    map = _obj({"watch": _tmpl([" ", _get(w, "s")(f2), " watches from the side. Different female. No second sex."]), "holdbreast": _tmpl([" ", _get(w, "s")(f2), " holds ", _get(w, "p")(f1), " breasts. ", _get(w, "s")(f1), " stays the one in the act."]), "holdhand": _tmpl([" ", _get(w, "s")(f2), " holds ", _get(w, "p")(f1), " hand. ", _get(w, "s")(f1), " stays the one in the act."]), "kisscheek": _tmpl([" ", _get(w, "s")(f2), " puts ", _get(w, "p")(f2), " mouth at ", _get(w, "p")(f1), " cheek. No second sex."]), "kneelbeside": _tmpl([" ", _get(w, "s")(f2), " kneels beside ", _get(w, "o")(f1), ". ", _get(w, "s")(f1), " stays the one in the act."]), "help": _tmpl([" ", _get(w, "s")(f2), " helps with a hand. ", _get(w, "s")(f1), " stays the one in the act. No second sex."]), "off": _tmpl([" ", _get(w, "s")(f2), " stays offscreen. Not a second female 1."])})
    return ((_get(map, doKey)) or (""))

def pickMale2(scene=None):
    males = _arr([s for s in (((_get(scene, "subs")) or (_arr([])))) if ((_get(s, "p")) or (_eq(_get(s, "pr"), "he")))])
    return ((_get(males, 1)) if (((_len(males)) > (1))) else (None))

def male2Line(w=None, scene=None, m2=None, id=None, cfg=None, shot=None):
    return male2LineCore(w, scene, m2, id, cfg)

def male2LineCore(w=None, scene=None, m2=None, id=None, cfg=None):
    if (not (m2)):
        return ""
    mode = ((((cfg) and (_get(cfg, "frameWho")))) or ("all"))
    if _eq(mode, "off"):
        return _tmpl([" ", _get(w, "s")(m2), " stays offscreen. Not a second male 1."])
    r = ((_get(scene, "roles")) or (_obj({})))
    her = ((((((_get(r, "mouth")) or (_get(r, "bottom")))) or (_get(r, "tits")))) or (_get(r, "top")))
    m1 = ((_get(r, "cock")) or (_get(r, "top")))
    if ((m1) and (_eq(m2, m1))):
        return ""
    forced = male2Action(w, m2, m1, her, ((cfg) and (_get(cfg, "m2Do"))))
    if forced:
        return forced
    if _eq(mode, "main"):
        return _tmpl([" ", _get(w, "s")(m2), " is only a shoulder or a hand at the edge. ", _get(w, "s")(m2), " does not copy ", _get(w, "p")(m1), " act."])
    pos = ((((_get(cfg, "bjPos")) if (_eq(id, "bj")) else (((_get(cfg, "sxPos")) if (((_eq(id, "piv")) or (_eq(id, "anal")))) else (id))))) or (""))
    bj = _obj({"kneel": _tmpl([" ", _get(w, "s")(m2), " stands at ", _get(w, "p")(her), " left side, not between ", _get(w, "p")(m1), " feet. ", _get(w, "p")(m2), " cock is at ", _get(w, "p")(her), " cheek. ", _get(w, "p")(m2), " hand is in ", _get(w, "p")(her), " hair. ", _get(w, "s")(her), " mouth stays on ", _get(w, "p")(m1), " cock. No second blowjob."]), "edge": _tmpl([" ", _get(w, "s")(m2), " sits next to ", _get(w, "o")(m1), " on the edge. ", _get(w, "p")(m2), " thigh touches ", _get(w, "p")(her), " shoulder. ", _get(w, "p")(m2), " cock is out by ", _get(w, "p")(her), " face. ", _get(w, "s")(her), " mouth stays on ", _get(w, "p")(m1), " cock."]), "stand": _tmpl([" ", _get(w, "s")(m2), " stands at ", _get(w, "p")(her), " other shoulder. ", _get(w, "p")(m2), " cock hangs by ", _get(w, "p")(her), " cheek. ", _get(w, "s")(m2), " holds ", _get(w, "p")(her), " head toward ", _get(w, "p")(m1), " cock."]), "lap": _tmpl([" ", _get(w, "s")(m2), " sits on the other side of ", _get(w, "p")(m1), " lap. ", _get(w, "p")(m2), " hand rests on ", _get(w, "p")(her), " back. ", _get(w, "s")(her), " head stays in ", _get(w, "p")(m1), " lap."]), "floor": _tmpl([" ", _get(w, "s")(m2), " stands over ", _get(w, "p")(her), " other shoulder. ", _get(w, "p")(m2), " cock is by ", _get(w, "p")(her), " face. ", _get(w, "s")(m2), " does not take ", _get(w, "p")(m1), " place between her knees."]), "side": _tmpl([" ", _get(w, "s")(m2), " stands in front of ", _get(w, "o")(her), " while ", _get(w, "s")(her), " works ", _get(w, "p")(m1), " cock from the side. ", _get(w, "p")(m2), " cock is near ", _get(w, "p")(her), " other cheek."]), "lyingback": _tmpl([" ", _get(w, "s")(m2), " kneels by ", _get(w, "p")(her), " shoulder, not over her face. ", _get(w, "s")(m1), " stays at her mouth."]), "edgehead": _tmpl([" ", _get(w, "s")(m2), " stands beside ", _get(w, "o")(m1), " at the surface edge. ", _get(w, "s")(m1), " stays at her mouth."]), "himlie": _tmpl([" ", _get(w, "s")(m2), " kneels by ", _get(w, "p")(m1), " hip. ", _get(w, "s")(m1), " stays on his back. ", _get(w, "s")(her), " mouth stays on ", _get(w, "p")(m1), " cock."]), "sitbetween": _tmpl([" ", _get(w, "s")(m2), " stands beside ", _get(w, "o")(m1), ". ", _get(w, "s")(her), " stays between ", _get(w, "p")(m1), " knees."]), "wall": _tmpl([" ", _get(w, "s")(m2), " stands off to the side. ", _get(w, "s")(m1), " stays upright. ", _get(w, "s")(her), " kneels in front."]), "bededge": _tmpl([" ", _get(w, "s")(m2), " stands beside ", _get(w, "o")(m1), ". ", _get(w, "s")(her), " stays at ", _get(w, "p")(m1), " cock."]), "allfours": _tmpl([" ", _get(w, "s")(m2), " kneels at ", _get(w, "p")(her), " shoulder. ", _get(w, "s")(m1), " stays in front of her face."]), "squat": _tmpl([" ", _get(w, "s")(m2), " stands at ", _get(w, "p")(her), " other side. ", _get(w, "s")(m1), " stays in front of her squat."]), "sidelie": _tmpl([" ", _get(w, "s")(m2), " kneels in front of ", _get(w, "p")(her), " face. ", _get(w, "s")(m1), " stays on his side."]), "sixty": _tmpl([" ", _get(w, "s")(m2), " stays off the 69 stack. ", _get(w, "s")(m1), " stays in the stack."]), "under": _tmpl([" ", _get(w, "s")(m2), " stands beside ", _get(w, "o")(m1), ", not over her face."]), "chair": _tmpl([" ", _get(w, "s")(m2), " stands beside ", _get(w, "o")(m1), ". ", _get(w, "s")(her), " stays between ", _get(w, "p")(m1), " knees."]), "desk": _tmpl([" ", _get(w, "s")(m2), " stands to the side. ", _get(w, "s")(her), " stays lower at ", _get(w, "p")(m1), " cock."]), "coucharm": _tmpl([" ", _get(w, "s")(m2), " stays behind them. ", _get(w, "s")(m1), " stays at the surface edge. ", _get(w, "s")(her), " mouth stays on ", _get(w, "p")(m1), " cock."]), "table": _tmpl([" ", _get(w, "s")(m2), " stands at the other side. ", _get(w, "s")(m1), " stays in front of her mouth."]), "reverse": _tmpl([" ", _get(w, "s")(m2), " stands at ", _get(w, "p")(her), " face while she faces away from ", _get(w, "o")(m1), ". ", _get(w, "s")(m1), " stays behind her head."]), "pronehim": _tmpl([" ", _get(w, "s")(m2), " kneels at ", _get(w, "p")(m1), " other hip. ", _get(w, "s")(m1), " stays on his stomach."]), "liftleg": _tmpl([" ", _get(w, "s")(m2), " holds ", _get(w, "p")(her), " lifted leg. ", _get(w, "s")(m1), " stays at her mouth."]), "doublehand": _tmpl([" ", _get(w, "s")(m2), " stands at ", _get(w, "p")(her), " shoulder. ", _get(w, "p")(her), " hands stay on ", _get(w, "p")(m1), " shaft."]), "betweenlegs": _tmpl([" ", _get(w, "s")(m2), " stands beside ", _get(w, "o")(m1), ". ", _get(w, "s")(her), " stays between ", _get(w, "p")(m1), " legs."]), "standing69": _tmpl([" ", _get(w, "s")(m2), " stays off the lift. ", _get(w, "s")(m1), " holds her. ", _get(w, "s")(her), " mouth stays on ", _get(w, "p")(m1), " cock."]), "proneglute": _tmpl([" ", _get(w, "s")(m2), " stays off her back. ", _get(w, "s")(her), " lies on her stomach. Her glutes stay visible. ", _get(w, "s")(m1), " stays at her face."])})
    sx = _obj({"missionary": _tmpl([" ", _get(w, "s")(m2), " kneels at ", _get(w, "p")(her), " head, not between ", _get(w, "p")(her), " legs. ", _get(w, "p")(m2), " cock is at ", _get(w, "p")(her), " mouth. ", _get(w, "s")(m1), " stays between ", _get(w, "p")(her), " legs and fucks her. ", _get(w, "s")(m2), " does not enter her."]), "doggy": _tmpl([" ", _get(w, "s")(m2), " kneels in front of ", _get(w, "p")(her), " face. ", _get(w, "p")(m2), " cock is at ", _get(w, "p")(her), " lips. ", _get(w, "s")(m1), " stays behind her hips. ", _get(w, "s")(m2), " does not fuck her from behind."]), "cowgirl": _tmpl([" ", _get(w, "s")(m2), " stands in front of ", _get(w, "p")(her), " face while she sits on ", _get(w, "o")(m1), ". ", _get(w, "p")(m2), " cock is at ", _get(w, "p")(her), " mouth. ", _get(w, "s")(m2), " is not under her."]), "standing": _tmpl([" ", _get(w, "s")(m2), " stands in front of ", _get(w, "o")(her), " and holds ", _get(w, "p")(her), " shoulders. ", _get(w, "s")(m1), " stays behind her hips. ", _get(w, "s")(m2), " does not enter her."]), "side": _tmpl([" ", _get(w, "s")(m2), " kneels at ", _get(w, "p")(her), " face while they lie on their sides. ", _get(w, "s")(m1), " stays behind her hips."]), "seated": _tmpl([" ", _get(w, "s")(m2), " stands beside them, ", _get(w, "p")(m2), " cock at ", _get(w, "p")(her), " face. ", _get(w, "s")(m1), " stays under her in the lap."]), "folded": _tmpl([" ", _get(w, "s")(m2), " holds ", _get(w, "p")(her), " ankles back for ", _get(w, "o")(m1), ". ", _get(w, "s")(m2), " stays at her head, not inside her."]), "prone": _tmpl([" ", _get(w, "s")(m2), " kneels by ", _get(w, "p")(her), " head. ", _get(w, "s")(m1), " stays on her back. ", _get(w, "s")(m2), " does not lie on her."])})
    intro = _tmpl([" ", _get(w, "s")(m2), " stands beside ", _get(w, "o")(m1), ", one step back. ", _get(w, "s")(m2), " watches. ", _get(w, "p")(m2), " hands stay off ", _get(w, "o")(her), ". Not a copy of ", _get(w, "p")(m1), " pose. SFW."])
    tease = _tmpl([" ", _get(w, "s")(m2), " stands at ", _get(w, "p")(her), " side. ", _get(w, "s")(m2), " may hold ", _get(w, "p")(her), " waist. ", _get(w, "s")(m1), " is the one she faces. ", _get(w, "s")(m2), " does not start sex."])
    breast = _tmpl([" ", _get(w, "s")(m2), " stands behind ", _get(w, "o")(her), " and holds ", _get(w, "p")(her), " shoulders. ", _get(w, "p")(m1), " cock stays between ", _get(w, "p")(her), " breasts. ", _get(w, "s")(m2), " does not take that spot."])
    cum = _tmpl([" ", _get(w, "s")(m2), " stays at ", _get(w, "p")(her), " side or at ", _get(w, "p")(her), " head. ", _get(w, "s")(m1), " is the one who cums in this shot. ", _get(w, "s")(m2), " holds ", _get(w, "p")(her), " hair or her shoulder. ", _get(w, "s")(m2), " does not cum in this shot."])
    if _eq(id, "introF"):
        return intro
    if _eq(id, "teaseF"):
        return tease
    if _eq(id, "hj"):
        return _tmpl([" ", _get(w, "s")(m2), " stays at ", _get(w, "p")(her), " other side. ", _get(w, "s")(her), " hands stay on ", _get(w, "p")(m1), " cock. ", _get(w, "s")(m2), " does not take the fist. No mouth."])
    if ((_eq(id, "titfuck")) or (_eq(id, "breastplay"))):
        return breast
    if _eq(id, "cumF"):
        return cum
    if _eq(id, "bj"):
        return ((_tmpl([" ", _get(w, "s")(m2), " stays where he already is. No new pose. ", _get(w, "s")(her), " mouth stays on ", _get(w, "p")(m1), " cock."])) if ((((not (pos))) or (_eq(pos, "undef")))) else (((_get(bj, pos)) or (_tmpl([" ", _get(w, "s")(m2), " stays in a different spot from ", _get(w, "o")(m1), "."])))))
    if ((_eq(id, "piv")) or (_eq(id, "anal"))):
        return ((_tmpl([" ", _get(w, "s")(m2), " stays where he already is. No new pose. ", _get(w, "s")(m1), " stays in her."])) if ((((not (pos))) or (_eq(pos, "undef")))) else (((_get(sx, pos)) or (_get(sx, "missionary")))))
    return _tmpl([" ", _get(w, "s")(m2), " stays in frame in a different spot from ", _get(w, "o")(m1), ". ", _get(w, "s")(m2), " watches or holds ", _get(w, "o")(her), ". No copy of ", _get(w, "p")(m1), " act."])

def pickFemale2(scene=None):
    fems = _arr([s for s in (((_get(scene, "subs")) or (_arr([])))) if _eq(_get(s, "pr"), "she")])
    return ((_get(fems, 1)) if (((_len(fems)) > (1))) else (None))

def female2Line(w=None, scene=None, f2=None, id=None, cfg=None, shot=None):
    return female2LineCore(w, scene, f2, id, cfg)

def female2LineCore(w=None, scene=None, f2=None, id=None, cfg=None):
    if (not (f2)):
        return ""
    mode = ((((cfg) and (_get(cfg, "frameWho")))) or ("all"))
    if _eq(mode, "off"):
        return _tmpl([" ", _get(w, "s")(f2), " stays offscreen. Not a second female 1."])
    r = ((_get(scene, "roles")) or (_obj({})))
    f1 = ((((((_first(s for s in (((_get(scene, "subs")) or (_arr([])))) if ((_eq(_get(s, "pr"), "she")) and (_neq(s, f2))))) or (_get(r, "mouth")))) or (_get(r, "bottom")))) or (_get(r, "top")))
    m1 = ((_get(r, "cock")) or (_get(r, "top")))
    forced = female2Action(w, f2, f1, m1, ((cfg) and (_get(cfg, "f2Do"))))
    if forced:
        return forced
    if _eq(mode, "main"):
        return _tmpl([" ", _get(w, "s")(f2), " is only a shoulder at the edge. ", _get(w, "s")(f2), " is not female 1."])
    pos = ((((_get(cfg, "bjPos")) if (_eq(id, "bj")) else (((_get(cfg, "sxPos")) if (((_eq(id, "piv")) or (_eq(id, "anal")))) else (id))))) or (""))
    bj = _obj({"kneel": _tmpl([" ", _get(w, "s")(f2), " kneels at ", _get(w, "p")(m1), " other hip, not in ", _get(w, "p")(f1), " spot between his feet. ", _get(w, "p")(f2), " hand is on ", _get(w, "p")(m1), " thigh. ", _get(w, "s")(f1), " keeps ", _get(w, "p")(f1), " mouth on ", _get(w, "p")(m1), " cock. No second blowjob."]), "edge": _tmpl([" ", _get(w, "s")(f2), " sits on the other side of the edge. ", _get(w, "s")(f1), " keeps the mouth on ", _get(w, "o")(m1), "."]), "stand": _tmpl([" ", _get(w, "s")(f2), " kneels at ", _get(w, "p")(m1), " side. ", _get(w, "s")(f1), " stays in front."]), "lap": _tmpl([" ", _get(w, "s")(f2), " sits beside ", _get(w, "o")(m1), ", not in the lap. ", _get(w, "s")(f1), " keeps her head in the lap."]), "floor": _tmpl([" ", _get(w, "s")(f2), " kneels beside ", _get(w, "o")(f1), ", not between ", _get(w, "p")(m1), " feet."]), "side": _tmpl([" ", _get(w, "s")(f2), " stays at ", _get(w, "p")(m1), " other hip while ", _get(w, "s")(f1), " works from the side."])})
    sx = _obj({"missionary": _tmpl([" ", _get(w, "s")(f2), " sits by ", _get(w, "p")(f1), " head and holds ", _get(w, "p")(f1), " hand. ", _get(w, "s")(f1), " stays on her back under ", _get(w, "o")(m1), ". ", _get(w, "s")(f2), " is not the one being fucked."]), "doggy": _tmpl([" ", _get(w, "s")(f2), " kneels in front of ", _get(w, "p")(f1), " face. ", _get(w, "s")(f1), " stays on hands and knees. ", _get(w, "s")(m1), " stays behind ", _get(w, "o")(f1), "."]), "cowgirl": _tmpl([" ", _get(w, "s")(f2), " sits beside them, not on ", _get(w, "o")(m1), ". ", _get(w, "s")(f1), " stays on top."]), "standing": _tmpl([" ", _get(w, "s")(f2), " stands at their side and holds ", _get(w, "p")(f1), " waist. ", _get(w, "s")(f1), " stays the one against ", _get(w, "o")(m1), "."]), "side": _tmpl([" ", _get(w, "s")(f2), " lies in front of ", _get(w, "p")(f1), " face. ", _get(w, "s")(f1), " stays the one ", _get(w, "s")(m1), " is behind."]), "seated": _tmpl([" ", _get(w, "s")(f2), " sits on the seat beside them. ", _get(w, "s")(f1), " stays in ", _get(w, "p")(m1), " lap."]), "folded": _tmpl([" ", _get(w, "s")(f2), " holds ", _get(w, "p")(f1), " knees back. ", _get(w, "s")(f1), " stays the one folded under ", _get(w, "o")(m1), "."]), "prone": _tmpl([" ", _get(w, "s")(f2), " lies beside ", _get(w, "o")(f1), ". ", _get(w, "s")(f1), " stays flat under ", _get(w, "o")(m1), "."])})
    if _eq(id, "introF"):
        return _tmpl([" ", _get(w, "s")(f2), " stands beside ", _get(w, "o")(f1), ", half a step back. ", _get(w, "s")(f2), " is a different female. SFW."])
    if _eq(id, "teaseF"):
        return _tmpl([" ", _get(w, "s")(f2), " watches from the side and may touch ", _get(w, "p")(f1), " arm. ", _get(w, "s")(f1), " does the tease. No sex."])
    if _eq(id, "hj"):
        return _tmpl([" ", _get(w, "s")(f2), " stays at ", _get(w, "p")(m1), " other hip. ", _get(w, "s")(f1), " keeps the hands on ", _get(w, "p")(m1), " cock. No second handjob stacked as a second act."])
    if ((_eq(id, "titfuck")) or (_eq(id, "breastplay"))):
        return _tmpl([" ", _get(w, "s")(f2), " holds ", _get(w, "p")(f1), " breasts from the side. ", _get(w, "p")(m1), " cock stays between ", _get(w, "p")(f1), " breasts."])
    if _eq(id, "cumF"):
        return _tmpl([" ", _get(w, "s")(f2), " stays at ", _get(w, "p")(f1), " side. ", _get(w, "s")(m1), " cums on ", _get(w, "o")(f1), ". ", _get(w, "s")(f2), " does not take the load."])
    if _eq(id, "bj"):
        return ((_tmpl([" ", _get(w, "s")(f2), " stays where she already is. No new pose. ", _get(w, "s")(f1), " keeps the mouth on him."])) if ((((not (pos))) or (_eq(pos, "undef")))) else (((_get(bj, pos)) or (_tmpl([" ", _get(w, "s")(f2), " stays beside ", _get(w, "o")(f1), "."])))))
    if ((_eq(id, "piv")) or (_eq(id, "anal"))):
        return ((_tmpl([" ", _get(w, "s")(f2), " stays where she already is. No new pose. ", _get(w, "s")(f1), " stays the one under him."])) if ((((not (pos))) or (_eq(pos, "undef")))) else (((_get(sx, pos)) or (_get(sx, "missionary")))))
    return _tmpl([" ", _get(w, "s")(f2), " stays in frame beside ", _get(w, "o")(f1), ". Different female. No copy of ", _get(w, "p")(f1), " act."])

def posDetail(scene=None, w=None):
    r = _get(scene, "roles")
    key = ((_get(scene, "posKey")) or (""))
    raw = ((_get(scene, "pos")) or (""))
    T = _get(r, "top")
    B = _get(r, "bottom")
    M = _get(r, "mouth")
    C = _get(r, "cock")
    cfg = ((_get(S, "cfg")) or (_obj({})))
    id = ((((_get(scene, "act")) and (_get(_get(scene, "act"), "id")))) or (""))
    if ((((((((((((((_eq(id, "introF")) and (_eq(_get(cfg, "introDo"), "undef")))) or (((_eq(id, "teaseF")) and (_eq(_get(cfg, "teaseDo"), "undef")))))) or (((_eq(id, "hj")) and (_eq(_get(cfg, "hjPos"), "undef")))))) or (((_eq(id, "bj")) and (_eq(_get(cfg, "bjPos"), "undef")))))) or (((((_eq(id, "titfuck")) or (_eq(id, "breastplay")))) and (_eq(_get(cfg, "brKind"), "undef")))))) or (((((_eq(id, "piv")) or (_eq(id, "anal")))) and (_eq(_get(cfg, "sxPos"), "undef")))))) or (((_eq(id, "cumF")) and (_eq(_get(cfg, "cumWhere"), "undef"))))):
        return ""
    if ((_eq(id, "bj")) or (_eq(key, "oralpos"))):
        bj = _obj({"kneel": _tmpl([_get(w, "s")(M), " is kneeling between ", _get(w, "p")(C), " feet. ", _get(w, "s")(C), " stands still. ", _get(w, "p")(M), " spine is long. ", _get(w, "p")(M), " hands rest on ", _get(w, "p")(C), " thighs. ", _get(w, "p")(M), " mouth is at ", _get(w, "p")(C), " cock height."]), "edge": _tmpl([_get(w, "s")(C), " stands at the edge of a surface. ", _get(w, "s")(M), " sits on that edge, ", _get(w, "p")(M), " feet down. ", _get(w, "p")(M), " head is at ", _get(w, "p")(C), " hips."]), "stand": _tmpl([_get(w, "s")(C), " stands. ", _get(w, "s")(M), " kneels in front of ", _get(w, "o")(C), ". ", _get(w, "p")(M), " mouth is at ", _get(w, "p")(C), " cock height."]), "lap": _tmpl([_get(w, "s")(C), " sits. ", _get(w, "s")(M), " has ", _get(w, "p")(M), " head in ", _get(w, "p")(C), " lap. ", _get(w, "p")(M), " cheek or ", _get(w, "p")(M), " mouth is on ", _get(w, "p")(C), " thighs. ", _get(w, "p")(M), " body lies or sits beside ", _get(w, "o")(C), ", ", _get(w, "p")(M), " head down in ", _get(w, "p")(C), " lap."]), "floor": _tmpl([_get(w, "s")(M), " kneels on the surface between ", _get(w, "p")(C), " feet. ", _get(w, "s")(C), " stands over ", _get(w, "o")(M), ". ", _get(w, "p")(M), " mouth is at ", _get(w, "p")(C), " cock height."]), "side": _tmpl([_get(w, "s")(M), " is at the side of ", _get(w, "p")(C), " hip, not between ", _get(w, "p")(C), " feet. ", _get(w, "s")(C), " sits or stands. ", _get(w, "p")(M), " mouth comes at ", _get(w, "p")(C), " cock from the side."]), "lyingback": _tmpl([_get(w, "s")(M), " lies on ", _get(w, "p")(M), " back. ", _get(w, "p")(M), " head is at ", _get(w, "p")(C), " hips. ", _get(w, "s")(C), " stands or kneels over ", _get(w, "p")(M), " face. ", _get(w, "p")(M), " mouth is at ", _get(w, "p")(C), " cock."]), "edgehead": _tmpl([_get(w, "s")(M), " lies on a surface with ", _get(w, "p")(M), " head off the edge. ", _get(w, "s")(C), " stands at that edge. ", _get(w, "p")(C), " cock is at ", _get(w, "p")(M), " mouth from above."]), "himlie": _tmpl([_get(w, "s")(C), " lies on ", _get(w, "p")(C), " back. ", _get(w, "s")(M), " is over ", _get(w, "p")(C), " hips, ", _get(w, "p")(M), " mouth on ", _get(w, "p")(C), " cock. ", _get(w, "s")(M), " may be on ", _get(w, "p")(M), " elbows between ", _get(w, "p")(C), " legs."]), "sitbetween": _tmpl([_get(w, "s")(C), " sits. ", _get(w, "p")(C), " knees are open. ", _get(w, "s")(M), " is between ", _get(w, "p")(C), " knees, ", _get(w, "p")(M), " mouth on ", _get(w, "p")(C), " cock."]), "wall": _tmpl([_get(w, "s")(C), " stands upright. ", _get(w, "s")(M), " kneels in front of ", _get(w, "o")(C), ". ", _get(w, "p")(M), " mouth is at ", _get(w, "p")(C), " cock."]), "bededge": _tmpl([_get(w, "s")(C), " stands at the surface edge. ", _get(w, "s")(M), " kneels at that edge. ", _get(w, "p")(M), " mouth is at ", _get(w, "p")(C), " cock."]), "allfours": _tmpl([_get(w, "s")(M), " is on ", _get(w, "p")(M), " hands and knees. ", _get(w, "s")(C), " stands or kneels in front of ", _get(w, "p")(M), " face. ", _get(w, "p")(M), " mouth is on ", _get(w, "p")(C), " cock."]), "squat": _tmpl([_get(w, "s")(M), " squats in front of ", _get(w, "o")(C), ". ", _get(w, "s")(C), " stands. ", _get(w, "p")(M), " mouth is at ", _get(w, "p")(C), " cock height."]), "sidelie": _tmpl([_get(w, "s")(M), " and ", _get(w, "s")(C), " lie on their sides. ", _get(w, "p")(M), " head is at ", _get(w, "p")(C), " hips. ", _get(w, "p")(M), " mouth is on ", _get(w, "p")(C), " cock."]), "sixty": _tmpl([_get(w, "s")(M), " and ", _get(w, "s")(C), " stack 69. ", _get(w, "p")(M), " mouth is on ", _get(w, "p")(C), " cock only. No second sex. No pussy on his mouth written as a second act."]), "under": _tmpl([_get(w, "s")(M), " is under ", _get(w, "o")(C), ". ", _get(w, "s")(C), " stands over ", _get(w, "p")(M), " face. ", _get(w, "p")(M), " mouth is on ", _get(w, "p")(C), " cock from below."]), "chair": _tmpl([_get(w, "s")(C), " sits. ", _get(w, "s")(M), " is between ", _get(w, "p")(C), " knees. ", _get(w, "p")(M), " mouth is on ", _get(w, "p")(C), " cock."])})
        return ((_get(bj, _get(cfg, "bjPos"))) or (""))
    if ((_eq(id, "hj")) or (_eq(key, "hjpos"))):
        hj = _obj({"kneel": _tmpl([_get(w, "s")(M), " kneels at ", _get(w, "p")(C), " hips. ", _get(w, "s")(C), " stands or sits still. ", _get(w, "p")(M), " hands are on ", _get(w, "p")(C), " cock. No mouth on him."]), "lap": _tmpl([_get(w, "s")(C), " sits. ", _get(w, "s")(M), " is beside ", _get(w, "o")(C), ", ", _get(w, "p")(M), " hand is in ", _get(w, "p")(C), " lap on ", _get(w, "p")(C), " cock."]), "sit": _tmpl([_get(w, "s")(M), " sits. ", _get(w, "s")(C), " stands in front of ", _get(w, "o")(M), ". ", _get(w, "p")(M), " hands reach ", _get(w, "p")(C), " cock at her face height."]), "side": _tmpl([_get(w, "s")(M), " is at the side of ", _get(w, "p")(C), " hip. ", _get(w, "p")(M), " hands come at ", _get(w, "p")(C), " cock from the side."]), "himlie": _tmpl([_get(w, "s")(C), " lies on his back. ", _get(w, "s")(M), " is over ", _get(w, "p")(C), " hips. ", _get(w, "p")(M), " hands work ", _get(w, "p")(C), " cock. He is the one on his back."]), "stand": _tmpl([_get(w, "s")(M), " and ", _get(w, "s")(C), " both stand. ", _get(w, "p")(M), " hands are on ", _get(w, "p")(C), " cock between them."]), "between": _tmpl([_get(w, "s")(C), " sits with his knees open. ", _get(w, "s")(M), " is between ", _get(w, "p")(C), " knees. ", _get(w, "p")(M), " hands are on ", _get(w, "p")(C), " cock."]), "proneglute": _tmpl([_get(w, "s")(M), " lies on her stomach. Her glutes are visible behind her. ", _get(w, "p")(M), " hands work ", _get(w, "p")(C), " cock at her face."]), "behind": _tmpl([_get(w, "s")(M), " stands or kneels behind ", _get(w, "o")(C), ". ", _get(w, "p")(M), " arms reach around his hips. ", _get(w, "p")(M), " hands stroke ", _get(w, "p")(C), " cock from behind. He faces away from her."]), "spoon": _tmpl([_get(w, "s")(M), " and ", _get(w, "s")(C), " lie on their sides, spooned. ", _get(w, "s")(M), " is behind or against him. ", _get(w, "p")(M), " hand reaches ", _get(w, "p")(C), " cock. They stay on their sides."]), "sitspread": _tmpl([_get(w, "s")(C), " sits. His knees are open. ", _get(w, "s")(M), " sits or kneels between ", _get(w, "p")(C), " knees. ", _get(w, "p")(M), " hands are on ", _get(w, "p")(C), " cock."]), "shestand": _tmpl([_get(w, "s")(C), " sits. ", _get(w, "s")(M), " stands over his lap. She bends at the waist. ", _get(w, "p")(M), " hands stroke ", _get(w, "p")(C), " cock from above."]), "bothkneel": _tmpl([_get(w, "s")(M), " and ", _get(w, "s")(C), " both kneel, facing each other or slightly offset. ", _get(w, "p")(M), " hands are on ", _get(w, "p")(C), " cock. Nobody is standing."]), "shelie": _tmpl([_get(w, "s")(M), " lies on her back. ", _get(w, "s")(C), " kneels over her ribs or hips. ", _get(w, "p")(M), " hands reach up and stroke ", _get(w, "p")(C), " cock above her."]), "thighsit": _tmpl([_get(w, "s")(C), " sits or lies back. ", _get(w, "s")(M), " sits on ", _get(w, "p")(C), " thighs, not on his cock. ", _get(w, "p")(M), " hands stroke ", _get(w, "p")(C), " cock between them. No penetration."]), "fly": _tmpl([_get(w, "s")(C), " still has pants or jeans on. The fly is open. ", _get(w, "p")(M), " hand works ", _get(w, "p")(C), " cock through the fly. The rest of his clothes stay."]), "under": _tmpl([_get(w, "s")(C), " stands. ", _get(w, "s")(M), " is below him, sitting or kneeling so her hands come up onto ", _get(w, "p")(C), " cock from underneath."]), "overhand": _tmpl([_get(w, "s")(M), " faces ", _get(w, "o")(C), ". ", _get(w, "p")(M), " fist is overhand on ", _get(w, "p")(C), " cock, wrist on top, stroking toward herself."])})
        return ((_get(hj, _get(cfg, "hjPos"))) or (""))
    sx = ((_get(cfg, "sxPos")) or (key))
    if ((((((_eq(id, "piv")) or (_eq(id, "anal")))) or (_includes(_arr(["missionary", "doggy", "cowgirl", "standing", "side", "seated", "folded", "prone"]), key)))) or (_includes(_arr(["missionary", "doggy", "cowgirl", "standing", "side", "seated", "folded", "prone"]), sx))):
        sexPos = _obj({"missionary": _tmpl([_get(w, "s")(B), " is on ", _get(w, "p")(B), " back. ", _get(w, "p")(B), " knees are open. ", _get(w, "s")(T), " is between ", _get(w, "p")(B), " legs, ", _get(w, "p")(T), " weight on ", _get(w, "p")(T), " arms. Missionary."]), "doggy": _tmpl([_get(w, "s")(B), " is on ", _get(w, "p")(B), " hands and ", _get(w, "p")(B), " knees. ", _get(w, "p")(B), " back is arched. ", _get(w, "s")(T), " is behind ", _get(w, "o")(B), ", ", _get(w, "p")(T), " hands on ", _get(w, "p")(B), " hips. Doggy."]), "cowgirl": _tmpl([_get(w, "s")(B), " sits on ", _get(w, "o")(T), ". ", _get(w, "s")(T), " is on ", _get(w, "p")(T), " back. ", _get(w, "p")(B), " knees are outside ", _get(w, "p")(T), " hips. ", _get(w, "p")(B), " hands on ", _get(w, "p")(T), " chest. Cowgirl. She is on top."]), "standing": _tmpl([_get(w, "s")(B), " and ", _get(w, "s")(T), " are standing. ", _get(w, "s")(T), " is behind or against ", _get(w, "o")(B), ". ", _get(w, "p")(T), " hips lock to ", _get(w, "p")(B), " hips."]), "side": _tmpl([_get(w, "s")(B), " and ", _get(w, "s")(T), " lie on their sides. ", _get(w, "p")(T), " hips tuck behind ", _get(w, "o")(B), ". ", _get(w, "p")(B), " top leg is open. Spoon / side."]), "seated": _tmpl([_get(w, "s")(T), " sits. ", _get(w, "s")(B), " sits in ", _get(w, "p")(T), " lap, ", _get(w, "p")(B), " weight down on ", _get(w, "o")(T), ". Seated."]), "folded": _tmpl([_get(w, "s")(B), " is on ", _get(w, "p")(B), " back with ", _get(w, "p")(B), " knees toward ", _get(w, "p")(B), " chest. ", _get(w, "s")(T), " presses ", _get(w, "o")(B), " folded."]), "prone": _tmpl([_get(w, "s")(B), " is flat on ", _get(w, "p")(B), " stomach. ", _get(w, "s")(T), " is on top of ", _get(w, "p")(B), " back. Prone."])})
        return ((((_get(sexPos, sx)) or (_get(sexPos, key)))) or (_get(sexPos, "missionary")))
    if ((((_eq(key, "breastpos")) or (_eq(id, "titfuck")))) or (_eq(id, "breastplay"))):
        return _tmpl([_get(w, "s")(B), " is in front of ", _get(w, "o")(((C) or (T))), ". ", _get(w, "p")(B), " chest is to ", _get(w, "p")(((C) or (T))), " torso. ", _get(w, "p")(B), " hands hold ", _get(w, "p")(B), " breasts."])
    if _eq(key, "solo"):
        return _tmpl([_get(w, "s")(T), " is in the frame. ", raw, "."])
    if _eq(key, "grouppos"):
        return _tmpl([_get(w, "s")(B), " is in the middle. ", raw, "."])
    return _tmpl([raw, ". ", _get(w, "s")(T), " and ", _get(w, "s")(B), " hold that shape."])

def actLine(scene=None, shot=None):
    w = speak()
    act = ((_get(shot, "act")) or (_get(scene, "act")))
    r = ((_get(shot, "roles")) or (assignRoles(act, _get(scene, "subs"))))
    id = _get(act, "id")
    ph = _get(shot, "phase")
    if _get(shot, "pos"):
        scene = _obj({**_spread(scene), "pos": _get(shot, "pos"), "posKey": ((_get(shot, "posKey")) or (_get(scene, "posKey"))), "act": act, "roles": r})
    M = _get(r, "mouth")
    C = _get(r, "cock")
    V = _get(r, "pussy")
    T = _get(r, "top")
    B = _get(r, "bottom")
    X = ((_get(_get(r, "extra"), 0)) or (None))
    pos = posDetail(scene, w)
    dyn = _obj({"bj": _obj({"notch": _tmpl([_get(w, "s")(M), " holds ", _get(w, "p")(C), " cock at ", _get(w, "p")(M), " lips. The head of ", _get(w, "p")(C), " cock rests on ", _get(w, "p")(M), " lower lip. ", _get(w, "s")(C), " does not thrust yet. ", _get(w, "s")(M), " looks up, then down at ", _get(w, "o")(C), ". ", _get(w, "p")(M), " hand stays on the base of ", _get(w, "p")(C), " cock."]), "enter": _tmpl([_get(w, "s")(M), " takes ", _get(w, "p")(C), " cock into ", _get(w, "p")(M), " mouth. ", _get(w, "p")(M), " lips seal on the head of ", _get(w, "p")(C), " cock, then slide down the first half. ", _get(w, "s")(C), " breathes out. ", _get(w, "s")(M), " starts a slow bob. ", _get(w, "p")(M), " cheeks hollow on the upstroke."]), "mid": _tmpl([_get(w, "s")(M), " sucks ", _get(w, "p")(C), " cock. ", _get(w, "p")(M), " mouth travels ", _get(w, "p")(C), " shaft, wet, even rhythm. ", _get(w, "p")(M), " hand twists the base of ", _get(w, "p")(C), " cock. ", _get(w, "s")(C), " keeps ", _get(w, "p")(C), " hips almost still and lets ", _get(w, "o")(M), " set the depth. ", _get(w, "p")(M), " spit shines on ", _get(w, "p")(C), " shaft."]), "deep": _tmpl([_get(w, "s")(M), " takes ", _get(w, "p")(C), " cock to the back of ", _get(w, "p")(M), " mouth and holds. ", _get(w, "p")(M), " throat works around ", _get(w, "o")(C), ". ", _get(w, "s")(C), " stays still. ", _get(w, "p")(M), " eyes water. ", _get(w, "s")(M), " swallows on ", _get(w, "p")(C), " shaft."]), "wreck": _tmpl([_get(w, "s")(M), " sucks ", _get(w, "o")(C), " sloppy. ", _get(w, "p")(M), " spit runs off ", _get(w, "p")(M), " chin onto ", _get(w, "p")(M), " hand. ", _get(w, "s")(C), " rests ", _get(w, "p")(C), " hand on ", _get(w, "p")(M), " head but does not slam. ", _get(w, "s")(M), " keeps the bob fast, loses the clean seal, stays on ", _get(w, "p")(C), " cock."]), "finish": _tmpl([_get(w, "s")(M), " keeps ", _get(w, "p")(C), " cock in ", _get(w, "p")(M), " mouth. ", _get(w, "p")(M), " tongue works the underside of ", _get(w, "p")(C), " cock. ", _get(w, "s")(C), " tightens and stays in ", _get(w, "p")(M), " mouth."]), "after": _tmpl([_get(w, "s")(M), " stays on ", _get(w, "p")(C), " cock, slower. Both breathe. ", _get(w, "p")(M), " mouth does not leave ", _get(w, "o")(C), "."])}), "cunn": _obj({"notch": _tmpl([_get(w, "s")(M), " puts ", _get(w, "p")(M), " mouth close to ", _get(w, "p")(V), " pussy. Breath hits the skin. ", _get(w, "s")(V), " opens ", _get(w, "p")(V), " thighs a little more."]), "enter": _tmpl([_get(w, "s")(M), " licks ", _get(w, "p")(V), " pussy, flat tongue, slow. ", _get(w, "s")(V), " puts a hand in ", _get(w, "p")(M), " hair."]), "mid": _tmpl([_get(w, "s")(M), " eats ", _get(w, "o")(V), ". ", _get(w, "p")(M), " pointed tongue is on ", _get(w, "p")(V), " clit, ", _get(w, "p")(M), " fingers low if ", _get(w, "p")(M), " hand is free. ", _get(w, "s")(V), " holds ", _get(w, "p")(M), " head and rolls ", _get(w, "p")(V), " hips into ", _get(w, "p")(M), " mouth."]), "deep": _tmpl([_get(w, "s")(M), " stays locked on ", _get(w, "p")(V), " clit. Small suck. ", _get(w, "s")(V), " shakes and keeps ", _get(w, "p")(V), " thighs open."]), "wreck": _tmpl([_get(w, "s")(M), " eats ", _get(w, "o")(V), " sloppy. ", _get(w, "p")(M), " face is wet. ", _get(w, "p")(V), " thighs close on ", _get(w, "p")(M), " ears then open again."]), "finish": _tmpl([_get(w, "s")(V), " comes on ", _get(w, "p")(M), " mouth. ", _get(w, "s")(M), " stays there through it."]), "after": _tmpl([_get(w, "s")(M), " rests ", _get(w, "p")(M), " mouth on ", _get(w, "o")(V), ". Slow lick. Both breathe."])}), "rim": _obj({"mid": _tmpl([_get(w, "s")(M), " spreads ", _get(w, "p")(B), " ass with both hands and licks. ", _get(w, "s")(B), " stays in the pose, head down or looking back. ", _get(w, "p")(M), " tongue works the hole in slow circles."]), "wreck": _tmpl([_get(w, "s")(M), " rims ", _get(w, "o")(B), " sloppy. Spit on the hole. ", _get(w, "s")(B), " pushes back into ", _get(w, "p")(M), " face."])}), "hj": _obj({"mid": _tmpl([_get(w, "s")(M), " strokes ", _get(w, "p")(C), " cock with a wet fist. Thumb on the ridge. The other hand on the balls or hip. ", _get(w, "s")(C), " watches the head move through the fist."]), "wreck": _tmpl([_get(w, "s")(M), " jerks ", _get(w, "o")(C), " fast and tight. Wrist snaps. ", _get(w, "s")(C), " hips start to meet the fist."])}), "finger": _obj({"mid": _tmpl([_get(w, "s")(T), " fingers ", _get(w, "o")(V), ". Two fingers curl inside. Palm on the clit. ", _get(w, "s")(V), " holds ", _get(w, "p")(V), " thighs open and moves on the hand."]), "wreck": _tmpl([_get(w, "s")(T), " finger-fucks ", _get(w, "o")(V), " hard. Wet sound. ", _get(w, "s")(V), " shakes and keeps taking it."])}), "trib": _obj({"mid": _tmpl([_get(w, "s")(T), " grinds ", _get(w, "p")(T), " pussy on ", _get(w, "o")(B), ". Wet slide. Hands on a hip or a breast. They keep the scissor and do not break it."]), "wreck": _tmpl([_get(w, "s")(T), " and ", _get(w, "s")(B), " grind sloppy. Hips slap. Neither pulls away."])}), "titfuck": _obj({"mid": _tmpl([_get(w, "s")(C), " fucks ", _get(w, "p")(B), " breasts. ", _get(w, "s")(B), " presses them around the shaft. The head pops out of the cleavage toward ", _get(w, "p")(B), " mouth. ", _get(w, "s")(C), " keeps a short thrust."]), "wreck": _tmpl([_get(w, "s")(C), " thrusts hard between ", _get(w, "p")(B), " breasts. ", _get(w, "s")(B), " licks the head on the outstroke. Spit makes it slick."])}), "breastplay": _obj({"mid": _tmpl([_get(w, "s")(T), " sucks ", _get(w, "p")(B), " breasts. One nipple in the mouth, a hand on the other. ", _get(w, "s")(B), " arches into it."])}), "piv": _obj({"notch": _tmpl([_get(w, "s")(C), " puts the head of ", _get(w, "p")(C), " cock on ", _get(w, "p")(V), " pussy. It notches the slit. Not inside yet. ", _get(w, "s")(V), " holds still and waits."]), "enter": _tmpl([_get(w, "s")(C), " slides ", _get(w, "p")(C), " cock into ", _get(w, "o")(V), ", slow, one long push. ", _get(w, "s")(V), " takes it and breathes out. Hips meet and pause."]), "mid": _tmpl([_get(w, "s")(C), " fucks ", _get(w, "o")(V), ". ", _get(w, "p")(C), " strokes are full and readable. ", _get(w, "p")(C), " hips drive. ", _get(w, "s")(V), " stays in the pose and moves with each thrust, ", _get(w, "p")(V), " hands on the surface or on ", _get(w, "p")(C), " back."]), "deep": _tmpl([_get(w, "s")(C), " stays buried in ", _get(w, "o")(V), ". Tiny grind only. ", _get(w, "s")(V), " clenches. They do not pull out."]), "wreck": _tmpl([_get(w, "s")(C), " fucks ", _get(w, "o")(V), " hard. Hips slap. ", _get(w, "s")(V), " is rocked in the pose and pushes back to meet ", _get(w, "o")(C), "."]), "finish": _tmpl([_get(w, "s")(C), " keeps the rhythm in ", _get(w, "o")(V), " and does not pull out yet."]), "after": _tmpl([_get(w, "s")(C), " stays inside ", _get(w, "o")(V), ". Both breathe. Small after-grind, no new position."])}), "anal": _obj({"notch": _tmpl([_get(w, "s")(C), " presses ", _get(w, "p")(C), " cock to ", _get(w, "p")(B), " ass. The head sits on the hole. Not in yet. ", _get(w, "s")(B), " holds the pose."]), "enter": _tmpl([_get(w, "s")(C), " pushes into ", _get(w, "p")(B), " ass, slow. ", _get(w, "s")(B), " takes it and grips the surface. ", _get(w, "s")(C), " stops deep, then starts small strokes."]), "mid": _tmpl([_get(w, "s")(C), " fucks ", _get(w, "p")(B), " ass. Steady in-and-out. Hands on ", _get(w, "p")(B), " hips. ", _get(w, "s")(B), " stays in the pose and looks forward or back."]), "deep": _tmpl([_get(w, "s")(C), " stays deep in ", _get(w, "p")(B), " ass. Almost no travel. ", _get(w, "s")(B), " clenches around it."]), "wreck": _tmpl([_get(w, "s")(C), " fucks ", _get(w, "p")(B), " ass hard. Hips slap. ", _get(w, "s")(B), " is shoved forward and pushes back onto ", _get(w, "o")(C), "."]), "finish": _tmpl([_get(w, "s")(C), " keeps ", _get(w, "p")(C), " cock in ", _get(w, "p")(B), " ass."]), "after": _tmpl([_get(w, "s")(C), " stays in ", _get(w, "p")(B), " ass. Both breathe."])}), "soloM": _obj({"mid": _tmpl([_get(w, "s")(T), " strokes ", _get(w, "p")(T), " own cock. Fist tight. Hips move into the hand. ", _get(w, "s")(T), " watches the head."])}), "soloF": _obj({"notch": _tmpl([_get(w, "s")(T), " puts a hand over ", _get(w, "p")(T), " pussy and holds it there."]), "enter": _tmpl([_get(w, "s")(T), " starts rubbing ", _get(w, "self")(T), ", slow circles on the clit."]), "mid": _tmpl([_get(w, "s")(T), " rubs ", _get(w, "p")(T), " own pussy. Two fingers in, palm on the clit. Hips roll into the hand."]), "wreck": _tmpl([_get(w, "s")(T), " fingers ", _get(w, "self")(T), " sloppy and fast. Wet sound. Thighs shake."]), "finish": _tmpl([_get(w, "s")(T), " comes on ", _get(w, "p")(T), " hand."]), "after": _tmpl([_get(w, "s")(T), " keeps the hand there and breathes."])}), "mirrorF": _obj({"notch": _tmpl([_get(w, "s")(T), " holds the phone up and looks at ", _get(w, "self")(T), " in the mirror."]), "enter": _tmpl([_get(w, "s")(T), " tilts the phone. ", _get(w, "s")(T), " checks face and chest in the glass."]), "mid": _tmpl([_get(w, "s")(T), " films ", _get(w, "self")(T), " in the mirror. Turns. Shows chest, then the back. The same face stays in the glass."]), "deep": _tmpl([_get(w, "s")(T), " holds the frame and looks at the reflection."]), "wreck": _tmpl([_get(w, "s")(T), " pulls clothes aside in the mirror and touches ", _get(w, "self")(T), "."]), "after": _tmpl([_get(w, "s")(T), " keeps the phone up."])}), "showcaseF": _obj({"notch": _tmpl([_get(w, "s")(T), " stands facing camera and is still."]), "enter": _tmpl([_get(w, "s")(T), " turns. Shows chest, then the back."]), "mid": _tmpl([_get(w, "s")(T), " presents the body. Weight shifts from one hip to the other. Looks at camera, then away."]), "deep": _tmpl([_get(w, "s")(T), " holds the pose."]), "wreck": _tmpl([_get(w, "s")(T), " bends or opens the stance and shows ", _get(w, "self")(T), "."]), "after": _tmpl([_get(w, "s")(T), " holds the last pose."])}), "undressF": _obj({"notch": _tmpl([_get(w, "s")(T), " still has clothes on. Hands find the first garment."]), "enter": _tmpl([_get(w, "s")(T), " starts taking clothes off. One strap or button at a time."]), "mid": _tmpl([_get(w, "s")(T), " pulls the top off. Bottoms start down the thighs. Chest is out. The same body stays in frame."]), "deep": _tmpl(["Clothes sit at the thighs. ", _get(w, "s")(T), " pauses."]), "wreck": _tmpl([_get(w, "s")(T), " yanks the last piece down."]), "after": _tmpl([_get(w, "s")(T), " stands in what is left."])}), "bendF": _obj({"notch": _tmpl([_get(w, "s")(T), " stands and starts to fold forward."]), "enter": _tmpl([_get(w, "s")(T), " bends. Looks back over a shoulder at camera."]), "mid": _tmpl([_get(w, "s")(T), " stays bent, ass to camera, face turned back. Hands on knees or the surface."]), "deep": _tmpl([_get(w, "s")(T), " holds the bend."]), "wreck": _tmpl([_get(w, "s")(T), " reaches back and spreads."]), "after": _tmpl([_get(w, "s")(T), " stays bent and looks back."])}), "spitroast": _obj({"notch": _tmpl([_get(w, "s")(M), " holds ", _get(w, "p")(C), " cock at the lips. Only the blowjob. No fucking in this shot."]), "enter": _tmpl([_get(w, "s")(M), " takes ", _get(w, "p")(C), " cock in the mouth. Only the blowjob."]), "mid": _tmpl([_get(w, "s")(((X) or (T))), " fucks ", _get(w, "o")(B), " from behind. Only this fuck. No oral in this shot."]), "deep": _tmpl([_get(w, "s")(((X) or (T))), " stays buried in ", _get(w, "o")(B), " from behind. Only this."]), "wreck": _tmpl([_get(w, "s")(((X) or (T))), " fucks ", _get(w, "o")(B), " hard from behind. Only this."]), "finish": _tmpl([_get(w, "s")(((X) or (T))), " keeps fucking ", _get(w, "o")(B), ". Only this."]), "after": _tmpl([_get(w, "s")(((X) or (T))), " stays in ", _get(w, "o")(B), ". Only this."])}), "dp": _obj({"mid": _tmpl([_get(w, "s")(C), " fucks ", _get(w, "p")(V), " pussy. Only vaginal in this shot."]), "wreck": _tmpl([_get(w, "s")(((X) or (T))), " fucks ", _get(w, "p")(V), " ass. Only anal in this shot."])}), "twoOnOneOral": _obj({"mid": _tmpl([_get(w, "s")(M), " has a mouth on the one body. Only one mouth in this shot."])}), "rideAndSit": _obj({"mid": _tmpl([_get(w, "s")(V), " rides ", _get(w, "p")(C), " cock. Only the ride. No face-sit in this shot."])}), "watch": _obj({"mid": _tmpl([_get(w, "s")(((C) or (T))), " fucks ", _get(w, "o")(B), ". ", _get(w, "s")(((X) or (M))), " only watches. No second sex act."])}), "introF": _obj({"mid": ""}), "teaseF": _obj({"mid": ""})})
    pack = ((_get(dyn, id)) or (_obj({"mid": _tmpl([_get(w, "s")(T), " keeps the act on ", _get(w, "o")(B), "."])})))
    text = _add(_add(pos, " "), ((((_get(pack, ph)) or (_get(pack, "mid")))) or (_get(pack, "wreck"))))
    cfg = syncBypassCfg(((_get(S, "cfg")) or (_obj({}))))
    byMap = _obj({"introF": ((gv("inBypassText", "")) if (gc("useInBypass")) else ("")), "teaseF": ((gv("teBypassText", "")) if (gc("useTeBypass")) else ("")), "hj": ((gv("hjBypassText", "")) if (gc("useHjBypass")) else ("")), "bj": ((gv("bjBypassText", "")) if (gc("useBjBypass")) else ("")), "titfuck": ((gv("brBypassText", "")) if (gc("useBrBypass")) else ("")), "breastplay": ((gv("brBypassText", "")) if (gc("useBrBypass")) else ("")), "piv": ((gv("sxBypassText", "")) if (gc("useSxBypass")) else ("")), "anal": ((gv("sxBypassText", "")) if (gc("useSxBypass")) else ("")), "cumF": ((gv("cuBypassText", "")) if (gc("useCuBypass")) else (""))})
    if ((_get(byMap, id)) and (_trim(_str(_get(byMap, id))))):
        text = _trim(_str(_get(byMap, id)))
        herN = ((((M) or (B))) or (T))
        she = (((("she") if (_eq(genderWord(herN), "female")) else ("he"))) if (herN) else ("she"))
        her = (((("her") if (_eq(genderWord(herN), "female")) else ("his"))) if (herN) else ("her"))
        moodPack = _obj({"calm": _tmpl([" MOOD calm, readable on ", her, " face. ", she, " keeps an even motion."]), "shy": _tmpl([" MOOD shy, readable on ", her, " face. ", she, " looks down then back."]), "eager": _tmpl([" MOOD eager, readable on ", her, " face. ", she, " leans in first."]), "hungry": _tmpl([" MOOD hungry, readable on ", her, " face. ", she, " keeps a greedy repeating motion."]), "playful": _tmpl([" MOOD playful, readable on ", her, " face. ", she, " breaks the rhythm once then returns."]), "needy": _tmpl([" MOOD needy, readable on ", her, " face. ", she, " does not ease off."]), "intense": _tmpl([" MOOD intense, readable on ", her, " face. Tight controlled motion."]), "spaced": _tmpl([" MOOD spaced out, readable on ", her, " face. Late loose motion."]), "tired": _tmpl([" MOOD tired, readable on ", her, " face. Heavy slow motion."]), "sweet": _tmpl([" MOOD sweet, readable on ", her, " face. Gentle even motion."]), "brat": _tmpl([" MOOD bratty, readable on ", her, " face. ", she, " pulls the pace then gives it back."]), "focused": _tmpl([" MOOD focused, readable on ", her, " face. Steady work rhythm."]), "drunk": _tmpl([" MOOD loose, readable on ", her, " face. Unsteady delayed motion."]), "scared": _tmpl([" MOOD nervous, readable on ", her, " face. Short tight moves."]), "proud": _tmpl([" MOOD showing off, readable on ", her, " face."]), "angry": _tmpl([" MOOD rough heat, readable on ", her, " face. Hard sharp moves."]), "sleepy": _tmpl([" MOOD sleepy, readable on ", her, " face. Slow drooping motion."]), "smug": _tmpl([" MOOD smug, readable on ", her, " face. Slow controlled pace."]), "lost": _tmpl([" MOOD lost in it, readable on ", her, " face. Automatic motion."]), "teary": _tmpl([" MOOD overwhelmed, readable on ", her, " face."]), "giggle": _tmpl([" MOOD giggly, readable on ", her, " face."]), "unwilling": _tmpl([" MOOD unwilling, readable on ", her, " face. Stiff late motion."]), "veryunwilling": _tmpl([" MOOD very unwilling, readable on ", her, " face. ", she, " fights the motion."])})
        if ((_neq(_get(cfg, "useFem"), False)) and (_get(moodPack, _get(cfg, "mood")))):
            text = _add(text, _get(moodPack, _get(cfg, "mood")))
        faceKeyB = _get(_obj({"introF": _get(cfg, "inFace"), "teaseF": _get(cfg, "teFace"), "hj": _get(cfg, "hjFace"), "bj": _get(cfg, "bjFace"), "titfuck": _get(cfg, "brFace"), "breastplay": _get(cfg, "brFace"), "piv": _get(cfg, "sxFace"), "anal": _get(cfg, "sxFace"), "cumF": _get(cfg, "cuFace")}), id)
        if ((((faceKeyB) and (_neq(faceKeyB, "off")))) and (_neq(faceKeyB, "any"))):
            text = _add(text, faceLine(w, ((((M) or (B))) or (T)), faceKeyB, _eq(id, "bj")))
        text = _add(text, relateLine(w, scene, cfg))
        text = _add(text, sizeFitLine(w, scene, id, cfg))
        text = _add(text, bodyInteractLine(w, scene, id, cfg))
        text = _add(text, forcedActLine(w, scene, id, cfg))
        return _trim(_replace(_add(formatBeat(id, cfg), text), _R("\\s+", "g"), " "))
    if _eq(id, "introF"):
        w = speak()
        intro = _obj({"look": _tmpl([_get(w, "s")(T), " stands or sits in the reference place. ", _get(w, "s")(T), " looks into camera. ", _get(w, "p")(T), " face is calm. ", _get(w, "p")(T), " hands stay at ", _get(w, "p")(T), " sides or in ", _get(w, "p")(T), " lap. SFW. No sex."]), "wave": _tmpl([_get(w, "s")(T), " lifts ", _get(w, "p")(T), " hand and waves at camera. ", _get(w, "s")(T), " smiles. ", _get(w, "p")(T), " other hand stays still. SFW. No sex."]), "sit": _tmpl([_get(w, "s")(T), " sits down. ", _get(w, "p")(T), " knees close or easy. ", _get(w, "s")(T), " settles and looks at camera. SFW. No sex."]), "walk": _tmpl([_get(w, "s")(T), " walks into frame a few steps. ", _get(w, "p")(T), " arms hang natural. ", _get(w, "s")(T), " stops and looks at camera. SFW. No sex."]), "turn": _tmpl([_get(w, "s")(T), " turns for camera, slow. ", _get(w, "s")(T), " shows ", _get(w, "p")(T), " front, then ", _get(w, "p")(T), " side, then ", _get(w, "p")(T), " back. SFW. No sex."]), "talk": _tmpl([_get(w, "s")(T), " looks at camera and says a short hi. ", _get(w, "p")(T), " mouth moves. SFW. No dirty talk. No sex."]), "lean": _tmpl([_get(w, "s")(T), " leans a little toward camera. ", _get(w, "p")(T), " shoulders come forward. ", _get(w, "s")(T), " looks at camera. SFW. No sex."]), "hair": _tmpl([_get(w, "s")(T), " lifts ", _get(w, "p")(T), " hand and fixes ", _get(w, "p")(T), " hair. ", _get(w, "s")(T), " looks at camera while ", _get(w, "p")(T), " fingers move through it. SFW. No sex."]), "smile": _tmpl([_get(w, "s")(T), " stays still and smiles at camera. ", _get(w, "p")(T), " hands do not wave. SFW. No sex."]), "stand": _tmpl([_get(w, "s")(T), " just stands in the reference place. ", _get(w, "p")(T), " weight on one hip. ", _get(w, "s")(T), " looks at camera, then away. SFW. No sex."]), "sitedge": _tmpl([_get(w, "s")(T), " sits on the edge of the surface. ", _get(w, "p")(T), " feet hang. ", _get(w, "s")(T), " looks at camera. SFW. No sex."]), "cross": _tmpl([_get(w, "s")(T), " sits and crosses ", _get(w, "p")(T), " legs. ", _get(w, "s")(T), " adjusts and looks at camera. SFW. No sex."]), "stretch": _tmpl([_get(w, "s")(T), " stretches ", _get(w, "p")(T), " arms up, then drops them. ", _get(w, "s")(T), " looks at camera. SFW. No sex."]), "yawn": _tmpl([_get(w, "s")(T), " yawns and covers ", _get(w, "p")(T), " mouth with one hand. Then ", _get(w, "s")(T), " looks at camera. SFW. No sex."]), "phone": _tmpl([_get(w, "s")(T), " holds a phone, looks at it, then looks up at camera. SFW. No sex."]), "door": _tmpl([_get(w, "s")(T), " comes in and stops in the same backdrop. ", _get(w, "s")(T), " looks at camera. SFW. No sex."]), "mirror": _tmpl([_get(w, "s")(T), " checks ", _get(w, "p")(T), " self in a mirror, then turns to camera. SFW. No sex."]), "fixcloth": _tmpl([_get(w, "s")(T), " straightens ", _get(w, "p")(T), " clothes with both hands. ", _get(w, "s")(T), " looks at camera. SFW. No sex."]), "sitclose": _tmpl([_get(w, "s")(T), " sits closer to ", _get(w, "o")(((C) or (T))), ". Clothes stay on. ", _get(w, "s")(T), " looks at camera or at ", _get(w, "o")(((C) or (T))), ". SFW. No sex."]), "nod": _tmpl([_get(w, "s")(T), " nods once at camera. ", _get(w, "p")(T), " hands stay still. SFW. No sex."]), "point": _tmpl([_get(w, "s")(T), " points at something off frame, then drops ", _get(w, "p")(T), " hand. SFW. No sex."]), "drink": _tmpl([_get(w, "s")(T), " takes a sip from a glass or bottle, then looks at camera. SFW. No sex."]), "wait": _tmpl([_get(w, "s")(T), " waits. ", _get(w, "s")(T), " shifts ", _get(w, "p")(T), " weight from one foot to the other. SFW. No sex."]), "kneelsoft": _tmpl([_get(w, "s")(T), " kneels on the surface, upright, clothes on. ", _get(w, "s")(T), " looks at camera. SFW. No sex."]), "tiehair": _tmpl([_get(w, "s")(T), " gathers ", _get(w, "p")(T), " hair and ties it back. ", _get(w, "s")(T), " looks at camera. SFW. No sex."]), "kickshoes": _tmpl([_get(w, "s")(T), " kicks off ", _get(w, "p")(T), " shoes and leaves them. ", _get(w, "s")(T), " looks at camera. SFW. No sex."]), "sitfloor": _tmpl([_get(w, "s")(T), " sits on the surface of the same backdrop. ", _get(w, "p")(T), " knees easy. ", _get(w, "s")(T), " looks at camera. SFW. No sex."]), "leanwall": _tmpl([_get(w, "s")(T), " leans ", _get(w, "p")(T), " back or shoulder on the backdrop. ", _get(w, "s")(T), " looks at camera. SFW. No sex."]), "lookhim": _tmpl([_get(w, "s")(T), " looks at ", _get(w, "o")(((C) or (T))), " first, then at camera. Clothes on. SFW. No sex."]), "shrug": _tmpl([_get(w, "s")(T), " shrugs once, then smiles at camera. SFW. No sex."]), "adjustsit": _tmpl([_get(w, "s")(T), " scoots back and sits proper. ", _get(w, "s")(T), " settles. SFW. No sex."]), "foldhands": _tmpl([_get(w, "s")(T), " folds ", _get(w, "p")(T), " hands in ", _get(w, "p")(T), " lap and looks at camera. SFW. No sex."]), "rubeyes": _tmpl([_get(w, "s")(T), " rubs ", _get(w, "p")(T), " eyes, then looks up at camera. SFW. No sex."]), "comein": _tmpl([_get(w, "s")(T), " comes in smiling. ", _get(w, "s")(T), " wants to be here. ", _get(w, "s")(T), " walks toward ", _get(w, "o")(((C) or (T))), ". SFW. No sex."]), "takehand": _tmpl([_get(w, "s")(T), " takes ", _get(w, "p")(((C) or (T))), " hand on purpose. ", _get(w, "s")(T), " keeps it. Willing. SFW. No sex."]), "sitwith": _tmpl([_get(w, "s")(T), " sits with ", _get(w, "o")(((C) or (T))), " on purpose, close. ", _get(w, "s")(T), " chose the spot. SFW. No sex."]), "leanhim": _tmpl([_get(w, "s")(T), " leans on ", _get(w, "o")(((C) or (T))), ". ", _get(w, "p")(T), " weight is on ", _get(w, "o")(((C) or (T))), ". Willing. SFW. No sex."]), "kisscheek": _tmpl([_get(w, "s")(T), " kisses ", _get(w, "p")(((C) or (T))), " cheek. One kiss. Faces close. SFW. No sex."]), "callhim": _tmpl([_get(w, "s")(T), " calls ", _get(w, "o")(((C) or (T))), " over with a hand. ", _get(w, "s")(T), " waits for ", _get(w, "o")(((C) or (T))), ". SFW. No sex."]), "patseat": _tmpl([_get(w, "s")(T), " pats the seat beside ", _get(w, "o")(T), ". ", _get(w, "s")(T), " wants ", _get(w, "o")(((C) or (T))), " there. SFW. No sex."]), "hugbrief": _tmpl([_get(w, "s")(T), " gives ", _get(w, "o")(((C) or (T))), " a short hug and stays close. Willing. SFW. No sex."]), "turnaway": _tmpl([_get(w, "s")(T), " turns ", _get(w, "p")(T), " face away from ", _get(w, "o")(((C) or (T))), " and from camera. ", _get(w, "s")(T), " does not want to look. SFW. No sex."]), "stepback": _tmpl([_get(w, "s")(T), " steps back from ", _get(w, "o")(((C) or (T))), ". Space opens. ", _get(w, "s")(T), " does not come closer. SFW. No sex."]), "pushhand": _tmpl([_get(w, "s")(T), " pushes ", _get(w, "p")(((C) or (T))), " hand off ", _get(w, "o")(T), ". ", _get(w, "s")(T), " does not want the touch. SFW. No sex."]), "armsx": _tmpl([_get(w, "s")(T), " crosses ", _get(w, "p")(T), " arms over ", _get(w, "p")(T), " chest. Closed. Unwilling. SFW. No sex."]), "lookdoor": _tmpl([_get(w, "s")(T), " looks toward the way out. ", _get(w, "s")(T), " does not look at ", _get(w, "o")(((C) or (T))), ". SFW. No sex."]), "sitfar": _tmpl([_get(w, "s")(T), " sits far from ", _get(w, "o")(((C) or (T))), ". A gap stays. ", _get(w, "s")(T), " does not close it. SFW. No sex."]), "shakehead": _tmpl([_get(w, "s")(T), " shakes ", _get(w, "p")(T), " head no. Clear refuse. SFW. No sex."]), "holdcloth": _tmpl([_get(w, "s")(T), " holds ", _get(w, "p")(T), " clothes closed with both hands. ", _get(w, "s")(T), " does not open them. SFW. No sex."]), "glare": _tmpl([_get(w, "s")(T), " glares at ", _get(w, "o")(((C) or (T))), ". Hard eyes. No smile. Hostile. SFW. No sex."]), "scoff": _tmpl([_get(w, "s")(T), " scoffs at ", _get(w, "o")(((C) or (T))), ". Short ugly sound. ", _get(w, "p")(T), " mouth curls. SFW. No sex."]), "snaptalk": _tmpl([_get(w, "s")(T), " snaps words at ", _get(w, "o")(((C) or (T))), ". Sharp mouth. ", _get(w, "s")(T), " does not come closer. SFW. No sex."]), "argue": _tmpl([_get(w, "s")(T), " argues. ", _get(w, "s")(T), " points at ", _get(w, "o")(((C) or (T))), ". Faces tight. SFW. No sex."]), "shove": _tmpl([_get(w, "s")(T), " shoves ", _get(w, "p")(((C) or (T))), " chest with both hands. Space opens. Hostile. SFW. No sex."]), "slaphand": _tmpl([_get(w, "s")(T), " slaps ", _get(w, "p")(((C) or (T))), " hand away. Fast. ", _get(w, "s")(T), " does not want the touch. SFW. No sex."]), "staredown": _tmpl([_get(w, "s")(T), " stares ", _get(w, "o")(((C) or (T))), " down. ", _get(w, "p")(T), " chin is up. ", _get(w, "s")(T), " does not look away first. SFW. No sex."]), "block": _tmpl([_get(w, "s")(T), " blocks ", _get(w, "p")(((C) or (T))), " path with ", _get(w, "p")(T), " body. ", _get(w, "s")(T), " will not let ", _get(w, "o")(((C) or (T))), " past. SFW. No sex."]), "turnback": _tmpl([_get(w, "s")(T), " turns ", _get(w, "p")(T), " whole back on ", _get(w, "o")(((C) or (T))), ". ", _get(w, "s")(T), " will not face ", _get(w, "o")(((C) or (T))), ". SFW. No sex."]), "refusesit": _tmpl([_get(w, "s")(T), " stays on ", _get(w, "p")(T), " feet when ", _get(w, "s")(((C) or (T))), " sits or waits. ", _get(w, "s")(T), " refuses the seat. SFW. No sex."]), "finger": _tmpl([_get(w, "s")(T), " points ", _get(w, "o")(((C) or (T))), " off, out of frame. Get out. SFW. No sex."]), "jaw": _tmpl([_get(w, "s")(T), " sets ", _get(w, "p")(T), " jaw. Hostile face. ", _get(w, "p")(T), " eyes stay hard on ", _get(w, "o")(((C) or (T))), ". SFW. No sex."])})
        text = ((_tmpl([_get(w, "s")(T), " looks. ", _get(w, "p")(T), " face is calm. SFW. No sex."])) if (_eq(_get(cfg, "introDo"), "undef")) else (((_get(intro, _get(cfg, "introDo"))) or (_get(intro, "look")))))
        text = _add(text, _add(_add(fLook(w, T, _get(cfg, "inLook"), C), fManHand(w, C, T, "right", _get(cfg, "inRH"))), fManHand(w, C, T, "left", _get(cfg, "inLH"))))
    if _eq(id, "teaseF"):
        w = speak()
        tease = _obj({"strap": _tmpl([_get(w, "s")(T), " hooks a finger under a strap and pulls it off ", _get(w, "p")(T), " shoulder. ", _get(w, "p")(T), " other hand stays on ", _get(w, "p")(T), " hip. No blowjob. No sex."]), "hem": _tmpl([_get(w, "s")(T), " lifts a hem with ", _get(w, "p")(T), " fingers. The fabric rides up ", _get(w, "p")(T), " thigh. ", _get(w, "s")(T), " holds it there. No blowjob. No sex."]), "turn": _tmpl([_get(w, "s")(T), " turns and shows ", _get(w, "p")(T), " back. ", _get(w, "s")(T), " looks over ", _get(w, "p")(T), " shoulder at camera. Clothes stay on. No blowjob. No sex."]), "lift": _tmpl([_get(w, "s")(T), " lifts ", _get(w, "p")(T), " top with both hands. ", _get(w, "p")(T), " stomach and chest come into frame. ", _get(w, "s")(T), " holds the lift. No blowjob. No sex."]), "bend": _tmpl([_get(w, "s")(T), " bends at the waist and looks back. ", _get(w, "p")(T), " hands find ", _get(w, "p")(T), " knees or the surface. No blowjob. No sex."]), "touch": _tmpl([_get(w, "s")(T), " runs ", _get(w, "p")(T), " hands over ", _get(w, "p")(T), " own body on top of the clothes. Chest, waist, thigh. No blowjob. No sex."]), "unzip": _tmpl([_get(w, "s")(T), " opens a zip or a button. ", _get(w, "p")(T), " fingers work it slow. The garment loosens. No blowjob. No sex."]), "thigh": _tmpl([_get(w, "s")(T), " slides ", _get(w, "p")(T), " hand down ", _get(w, "p")(T), " own thigh. ", _get(w, "s")(T), " watches ", _get(w, "p")(T), " hand. No blowjob. No sex."]), "neck": _tmpl([_get(w, "s")(T), " touches ", _get(w, "p")(T), " own neck, then the top of ", _get(w, "p")(T), " chest. Slow. No blowjob. No sex."]), "sitopen": _tmpl([_get(w, "s")(T), " sits and opens ", _get(w, "p")(T), " knees. ", _get(w, "p")(T), " hands rest on ", _get(w, "p")(T), " thighs. Clothes stay. No blowjob. No sex."]), "flash": _tmpl([_get(w, "s")(T), " pulls ", _get(w, "p")(T), " top down for a second. ", _get(w, "p")(T), " chest shows, then ", _get(w, "s")(T), " covers again. No blowjob. No sex."]), "waist": _tmpl([_get(w, "s")(T), " hooks both thumbs in ", _get(w, "p")(T), " waistband and tugs it down a little, then stops. No blowjob. No sex."]), "asidep": _tmpl([_get(w, "s")(T), " pulls fabric aside at the join and holds it. No mouth on him. No penetration. No blowjob. No sex."]), "hips": _tmpl([_get(w, "s")(T), " rolls ", _get(w, "p")(T), " hips slow. Clothes stay on. The motion is the tease. No blowjob. No sex."]), "grind": _tmpl([_get(w, "s")(T), " grinds on ", _get(w, "o")(((C) or (T))), " over clothes. Hips press and slide. Nothing goes in. No blowjob. No sex."]), "lap": _tmpl([_get(w, "s")(T), " sits across ", _get(w, "p")(((C) or (T))), " lap, clothes on. ", _get(w, "s")(T), " settles and shifts ", _get(w, "p")(T), " weight. No blowjob. No sex."]), "crawl": _tmpl([_get(w, "s")(T), " crawls closer on hands and knees. ", _get(w, "s")(T), " stops in front of ", _get(w, "o")(((C) or (T))), ". No mouth on him yet. No blowjob. No sex."]), "lieback": _tmpl([_get(w, "s")(T), " lies back and brings ", _get(w, "p")(T), " knees up. Clothes stay. ", _get(w, "s")(T), " holds that open shape. No blowjob. No sex."]), "squeeze": _tmpl([_get(w, "s")(T), " squeezes ", _get(w, "p")(T), " breasts over the clothes with both hands. No blowjob. No sex."]), "ass": _tmpl([_get(w, "s")(T), " turns, shows ", _get(w, "p")(T), " ass, and looks back. ", _get(w, "s")(T), " may tug the fabric up a little. No blowjob. No sex."]), "licklips": _tmpl([_get(w, "s")(T), " licks ", _get(w, "p")(T), " lips slow and stays close. No mouth on him. No blowjob. No sex."]), "hairtoss": _tmpl([_get(w, "s")(T), " tosses ", _get(w, "p")(T), " hair and leans ", _get(w, "p")(T), " chest forward. Pause. No blowjob. No sex."]), "pullhim": _tmpl([_get(w, "s")(T), " grabs ", _get(w, "p")(((C) or (T))), " shirt or waist and pulls ", _get(w, "o")(((C) or (T))), " in. Faces close. No kiss stacked. No blowjob. No sex."]), "trace": _tmpl([_get(w, "s")(T), " traces ", _get(w, "p")(((C) or (T))), " zipper with one finger. ", _get(w, "s")(T), " does not take ", _get(w, "o")(((C) or (T))), " in ", _get(w, "p")(T), " mouth. No blowjob. No sex."]), "kissneck": _tmpl([_get(w, "s")(T), " puts ", _get(w, "p")(T), " mouth on ", _get(w, "p")(((C) or (T))), " neck. One kiss. Faces close. No blowjob. No sex."]), "ear": _tmpl([_get(w, "s")(T), " puts ", _get(w, "p")(T), " mouth at ", _get(w, "p")(((C) or (T))), " ear and stays there. No blowjob. No sex."]), "straddle": _tmpl([_get(w, "s")(T), " straddles ", _get(w, "o")(((C) or (T))), ", clothes on. ", _get(w, "s")(T), " sits across ", _get(w, "p")(((C) or (T))), " lap and holds still. Nothing goes in. No blowjob. No sex."]), "pushdown": _tmpl([_get(w, "s")(T), " pushes ", _get(w, "o")(((C) or (T))), " back onto the surface with both hands. ", _get(w, "s")(T), " stays over ", _get(w, "o")(((C) or (T))), ". Clothes on. No blowjob. No sex."]), "guidehand": _tmpl([_get(w, "s")(T), " takes ", _get(w, "p")(((C) or (T))), " hand and puts it on ", _get(w, "p")(T), " waist. Holds it there. No blowjob. No sex."]), "bitelip": _tmpl([_get(w, "s")(T), " bites ", _get(w, "p")(T), " own lower lip and looks at ", _get(w, "o")(((C) or (T))), " or camera. Pause. No blowjob. No sex."]), "skirtup": _tmpl([_get(w, "s")(T), " hikes ", _get(w, "p")(T), " skirt or hem with both hands and holds it. No blowjob. No sex."]), "braoff": _tmpl([_get(w, "s")(T), " slides one strap down ", _get(w, "p")(T), " shoulder. The bra stays on. No blowjob. No sex."]), "peek": _tmpl([_get(w, "s")(T), " lifts ", _get(w, "p")(T), " own top and peeks down, then looks at camera. No blowjob. No sex."]), "spin": _tmpl([_get(w, "s")(T), " turns a slow full spin in place. Clothes stay on. ", _get(w, "s")(T), " stops facing camera. No blowjob. No sex."]), "onallfours": _tmpl([_get(w, "s")(T), " gets on hands and knees and looks back. Clothes stay. No blowjob. No sex."]), "foot": _tmpl([_get(w, "s")(T), " sets one foot on ", _get(w, "p")(((C) or (T))), " thigh and holds that pose. Clothes on. No blowjob. No sex."]), "undobelt": _tmpl([_get(w, "s")(T), " undoes ", _get(w, "p")(((C) or (T))), " belt or button and stops. ", _get(w, "s")(T), " does not take ", _get(w, "o")(((C) or (T))), " in ", _get(w, "p")(T), " mouth. No blowjob. No sex."]), "shirtuphim": _tmpl([_get(w, "s")(T), " lifts ", _get(w, "p")(((C) or (T))), " shirt with both hands. No mouth on him. No blowjob. No sex."]), "closehips": _tmpl([_get(w, "s")(T), " presses ", _get(w, "p")(T), " hips to ", _get(w, "o")(((C) or (T))), ", clothes on. A grind, nothing goes in. No blowjob. No sex."]), "whisper": _tmpl([_get(w, "s")(T), " leans in like ", _get(w, "s")(T), " whispers at ", _get(w, "p")(((C) or (T))), " ear. Mouth close. No blowjob. No sex."]), "mirrorpose": _tmpl([_get(w, "s")(T), " poses for a mirror, one hip out, then looks back at camera. Clothes on. No blowjob. No sex."]), "hippop": _tmpl([_get(w, "s")(T), " pops one hip out and holds it. Clothes on. No blowjob. No sex."]), "slowundress": _tmpl([_get(w, "s")(T), " takes one piece of clothing off and stops. The rest stays. No blowjob. No sex."]), "braopen": _tmpl([_get(w, "s")(T), " opens ", _get(w, "p")(T), " bra in front and keeps it on ", _get(w, "p")(T), " shoulders. No blowjob. No sex."]), "pantypeel": _tmpl([_get(w, "s")(T), " peels ", _get(w, "p")(T), " underwear down an inch and holds it. No blowjob. No sex."]), "wetfinger": _tmpl([_get(w, "s")(T), " wets a finger and traces ", _get(w, "p")(T), " lower lip. No mouth on him. No blowjob. No sex."]), "sitonthigh": _tmpl([_get(w, "s")(T), " sits on ", _get(w, "p")(((C) or (T))), " thigh, clothes on. ", _get(w, "s")(T), " balances there. No blowjob. No sex."]), "handswalk": _tmpl([_get(w, "s")(T), " walks ", _get(w, "p")(T), " hands up ", _get(w, "p")(((C) or (T))), " chest. Stops at the collar. No blowjob. No sex."]), "lookbackcrawl": _tmpl([_get(w, "s")(T), " crawls a step away and looks back over ", _get(w, "p")(T), " shoulder. Clothes on. No blowjob. No sex."]), "rubclothed": _tmpl([_get(w, "s")(T), " rubs ", _get(w, "self")(T), " over the clothes, slow. No fingers in. No blowjob. No sex."]), "showpanties": _tmpl([_get(w, "s")(T), " lifts a hem and shows ", _get(w, "p")(T), " underwear, then holds it. No blowjob. No sex."]), "kneesqueeze": _tmpl([_get(w, "s")(T), " squeezes ", _get(w, "p")(T), " knees together, then opens them. Clothes on. No blowjob. No sex."]), "startundress": _tmpl([_get(w, "s")(T), " starts to take a garment off for ", _get(w, "o")(((C) or (T))), ". Willing. Stops before nude if that is the beat. No blowjob. No sex."]), "puthishand": _tmpl([_get(w, "s")(T), " takes ", _get(w, "p")(((C) or (T))), " hand and puts it on ", _get(w, "p")(T), " chest over clothes. ", _get(w, "s")(T), " keeps it there. Willing. No blowjob. No sex."]), "openforhim": _tmpl([_get(w, "s")(T), " opens ", _get(w, "p")(T), " knees toward ", _get(w, "o")(((C) or (T))), " on purpose. Clothes stay. Willing. No blowjob. No sex."]), "pullhip": _tmpl([_get(w, "s")(T), " pulls ", _get(w, "p")(((C) or (T))), " hips in. Clothes on. Nothing goes in. Willing. No blowjob. No sex."]), "showhim": _tmpl([_get(w, "s")(T), " turns ", _get(w, "p")(T), " body to show ", _get(w, "o")(((C) or (T))), ". ", _get(w, "s")(T), " wants ", _get(w, "o")(((C) or (T))), " to look. No blowjob. No sex."]), "kissdown": _tmpl([_get(w, "s")(T), " kisses down ", _get(w, "p")(((C) or (T))), " chest. Stops above the belt. Willing. No blowjob. No sex."]), "climbhim": _tmpl([_get(w, "s")(T), " climbs onto ", _get(w, "o")(((C) or (T))), ", clothes on. ", _get(w, "s")(T), " chose it. Nothing goes in. No blowjob. No sex."]), "beglook": _tmpl([_get(w, "s")(T), " looks at ", _get(w, "o")(((C) or (T))), " like ", _get(w, "s")(T), " wants the next act. Mouth parted. Still only a tease. No blowjob. No sex."]), "coverup": _tmpl([_get(w, "s")(T), " covers ", _get(w, "p")(T), " chest or lap with both hands. ", _get(w, "s")(T), " does not want the tease. Clothes stay. No blowjob. No sex."]), "holdhem": _tmpl([_get(w, "s")(T), " holds ", _get(w, "p")(T), " hem down so it cannot lift. ", _get(w, "s")(T), " fights the tease. No blowjob. No sex."]), "twistaway": _tmpl([_get(w, "s")(T), " twists ", _get(w, "p")(T), " body away from ", _get(w, "o")(((C) or (T))), ". ", _get(w, "s")(T), " does not present. No blowjob. No sex."]), "pushchest": _tmpl([_get(w, "s")(T), " pushes on ", _get(w, "p")(((C) or (T))), " chest to make space. ", _get(w, "s")(T), " does not pull ", _get(w, "o")(((C) or (T))), " in. No blowjob. No sex."]), "clampknees": _tmpl([_get(w, "s")(T), " clamps ", _get(w, "p")(T), " knees shut. ", _get(w, "s")(T), " does not open. Clothes on. No blowjob. No sex."]), "fixstrap": _tmpl([_get(w, "s")(T), " puts a strap or hem back in place. ", _get(w, "s")(T), " covers what was shown. No blowjob. No sex."]), "turnface": _tmpl([_get(w, "s")(T), " turns ", _get(w, "p")(T), " face away while the tease happens. ", _get(w, "s")(T), " will not look. No blowjob. No sex."]), "grabwrist": _tmpl([_get(w, "s")(T), " grabs ", _get(w, "p")(((C) or (T))), " wrist and stops ", _get(w, "p")(((C) or (T))), " hand. ", _get(w, "s")(T), " does not want that touch. No blowjob. No sex."])})
        text = ((_tmpl([_get(w, "s")(T), " teases. Hands on clothes. No blowjob. No sex."])) if (_eq(_get(cfg, "teaseDo"), "undef")) else (((_get(tease, _get(cfg, "teaseDo"))) or (_get(tease, "strap")))))
        text = _add(text, _add(_add(fLook(w, T, _get(cfg, "teLook"), C), fManHand(w, C, T, "right", _get(cfg, "teRH"))), fManHand(w, C, T, "left", _get(cfg, "teLH"))))
    if _eq(id, "hj"):
        grip = _obj({"one": _tmpl([_get(w, "s")(M), " strokes ", _get(w, "p")(C), " cock with one wet fist. ", _get(w, "p")(M), " thumb works the ridge. No mouth on him. No penetration."]), "two": _tmpl([_get(w, "s")(M), " uses both hands on ", _get(w, "p")(C), " cock. One fist over the other. Both slide. No mouth on him. No penetration."]), "twist": _tmpl([_get(w, "s")(M), " strokes ", _get(w, "p")(C), " cock and twists her wrist on the upstroke. The fist turns around the shaft. No mouth on him."]), "head": _tmpl([_get(w, "s")(M), " works the head of ", _get(w, "p")(C), " cock with her fist and thumb. Short strokes on the glans. No mouth on him."]), "balls": _tmpl([_get(w, "s")(M), " strokes ", _get(w, "p")(C), " shaft with one hand. Her other hand holds ", _get(w, "p")(C), " balls. No mouth on him."])})
        tempo = _obj({"slow": " She strokes slow. Long pull. Pause at the head.", "even": " She keeps an even stroke. Same speed up and down.", "fast": " She jerks fast. Short tight strokes. Wrist snaps."})
        pose = ((((_add(pos, " ")) if (pos) else (""))) if (((((_get(cfg, "hjPos")) and (_neq(_get(cfg, "hjPos"), "undef")))) and (_neq(_get(cfg, "hjPos"), "any")))) else (""))
        g = ((_get(grip, _get(cfg, "hjGrip"))) or (_tmpl([_get(w, "s")(M), " gives ", _get(w, "o")(C), " a handjob. ", _get(w, "p")(M), " hands work ", _get(w, "p")(C), " cock. No mouth on him. No sex."])))
        text = _add(pose, g)
        text = _add(text, _add(_add(_add(fLook(w, M, _get(cfg, "hjLook"), C), ((_get(tempo, _get(cfg, "hjTempo"))) or (""))), fManHand(w, C, M, "right", _get(cfg, "hjRH"))), fManHand(w, C, M, "left", _get(cfg, "hjLH"))))
    if _eq(id, "bj"):
        depth = _obj({"lick": _tmpl([_get(w, "s")(M), " licks ", _get(w, "p")(C), " cock only. ", _get(w, "p")(M), " tongue works the head and the underside. ", _get(w, "p")(M), " mouth does not take ", _get(w, "o")(C), " in yet."]), "lips": _tmpl([_get(w, "s")(M), " keeps ", _get(w, "p")(M), " lips on the head of ", _get(w, "p")(C), " cock. Short sucks. ", _get(w, "p")(M), " tongue under the ridge. No deep take."]), "half": _tmpl([_get(w, "s")(M), " takes half of ", _get(w, "p")(C), " shaft into ", _get(w, "p")(M), " mouth. ", _get(w, "p")(M), " hand covers the rest. Even bob."]), "full": _tmpl([_get(w, "s")(M), " strokes ", _get(w, "p")(C), " cock with ", _get(w, "p")(M), " whole mouth, base to head and back. ", _get(w, "p")(M), " lips stay sealed."]), "deep": _tmpl([_get(w, "s")(M), " takes ", _get(w, "p")(C), " cock deep and holds. ", _get(w, "p")(M), " throat works. ", _get(w, "s")(C), " stays still."])})
        if _get(depth, _get(cfg, "bjDepth")):
            text = _add(_add(pos, " "), _get(depth, _get(cfg, "bjDepth")))
        wet = _obj({"clean": _tmpl([" ", _get(w, "p")(M), " lips stay clean."]), "wet": _tmpl([" ", _get(w, "p")(M), " mouth is wet on ", _get(w, "p")(C), " cock."]), "sloppy": _tmpl([" ", _get(w, "p")(M), " spit runs on ", _get(w, "p")(C), " shaft and on ", _get(w, "p")(M), " chin."])})
        tempo = _obj({"slow": _tmpl([" ", _get(w, "s")(M), " moves ", _get(w, "p")(M), " mouth slow."]), "even": _tmpl([" ", _get(w, "s")(M), " keeps an even bob."]), "fast": _tmpl([" ", _get(w, "s")(M), " bobs fast."])})
        hands = _obj({"base": _tmpl([" ", _get(w, "p")(M), " hand stays on the base of ", _get(w, "p")(C), " cock."]), "two": _tmpl([" ", _get(w, "s")(M), " uses both of ", _get(w, "p")(M), " hands on ", _get(w, "p")(C), " shaft."]), "balls": _tmpl([" ", _get(w, "p")(M), " other hand is on ", _get(w, "p")(C), " balls."]), "thighs": _tmpl([" ", _get(w, "p")(M), " hands stay on ", _get(w, "p")(C), " thighs."]), "none": _tmpl([" ", _get(w, "s")(M), " uses ", _get(w, "p")(M), " mouth only. ", _get(w, "p")(M), " hands stay off ", _get(w, "p")(C), " cock."])})
        text = _add(text, _add(_add(_add(_add(_add(fLook(w, M, _get(cfg, "bjLook"), C), ((_get(wet, _get(cfg, "bjWet"))) or (""))), ((_get(tempo, _get(cfg, "bjTempo"))) or (""))), ((_get(hands, _get(cfg, "bjHands"))) or (""))), fManHand(w, C, M, "right", _get(cfg, "bjRH"))), fManHand(w, C, M, "left", _get(cfg, "bjLH"))))
    if _eq(id, "cumF"):
        finish = ((_get(cfg, "cuFinish")) or ("pulse"))
        where = (("undef") if ((((not (_get(cfg, "cumWhere")))) or (_eq(_get(cfg, "cumWhere"), "undef")))) else (_get(cfg, "cumWhere")))
        closed = _test(_R("mouth|swallow|inside", ""), where)
        if ((closed) and (((_eq(finish, "spray")) or (_eq(finish, "ropes"))))):
            finish = "pulse"
        if ((_eq(where, "hand")) and (_eq(finish, "spray"))):
            finish = "dribble"
        how = _obj({"pulse": _tmpl([" FINISH TYPE pulse. Cause: ", _get(w, "p")(C), " cock hitch-pulses at the base. Effect: thick viscous opaque white cum leaves the slit in short pumps, not a water burst. Material: dense, pearlescent, ropey, not watery. Sound: a wet pulse and a breath, not a gunshot. End: cum already on or in the target, sagging under gravity."]), "leak": _tmpl([" FINISH TYPE leak. Cause: ", _get(w, "p")(C), " cock stays almost still. Effect: viscous cum oozes and folds from the slit in a slow heave. Material: thick, glossy, clings to the glans. Sound: almost silent wet. End: a hanging bead stretches, then drops."]), "dribble": " FINISH TYPE dribble. Cause: small pulses. Effect: beads of viscous cum well at the slit and run, no mid-air burst. Material: creamy, clotted, sticks. Sound: tiny wet ticks. End: beads cling, then slide.", "ropes": _tmpl([" FINISH TYPE ropes. Cause: ", _get(w, "p")(C), " cock pulses hard. Effect: long elastic ligaments of thick white cum travel, then land. Material: dense ropey viscous, holds shape mid-air, not juice, not yogurt splash. Sound: wet pulses matched to each rope. End: ropes sit raised on skin, then sag and drip."]), "spray": " FINISH TYPE spray. Cause: a hard pulse at the slit. Effect: a short burst of viscous strands, then they fall. Material: still thick white cum, not water crowning. Sound: one wet burst, then drip. End: strands collapse onto skin and run."})
        qty = _obj({"drops": " Quantity: small drops only. One or two beads. Not a flood.", "little": " Quantity: a little. One or two short pulses.", "normal": " Quantity: a normal load. Three or four thick pulses.", "heavy": " Quantity: a heavy load. Many pulses. It keeps pumping.", "huge": " Quantity: a huge load. Pulse after pulse. Pools and overflows.", "gallons": " Quantity: gallons. Unreal pour. It sheets and keeps coming."})
        land = _obj({"mouth": _tmpl(["Land: inside ", _get(w, "p")(M), " mouth. ", _get(w, "s")(C), " cums. ", _get(w, "p")(C), " cock stays between ", _get(w, "p")(M), " lips. Cum hits ", _get(w, "p")(M), " tongue and pools. ", _get(w, "p")(M), " lips stay sealed so it does not spray out. Extra cum leaks at the corner, hangs, drips to ", _get(w, "p")(M), " chin."]), "swallow": _tmpl(["Land: inside ", _get(w, "p")(M), " mouth. ", _get(w, "s")(C), " cums. ", _get(w, "s")(M), " swallows. ", _get(w, "p")(M), " throat moves once per pulse. A viscous string stays on ", _get(w, "p")(C), " cock when ", _get(w, "p")(M), " lips ease back."]), "tongue": _tmpl(["Land: ", _get(w, "p")(M), " tongue. ", _get(w, "s")(M), " holds ", _get(w, "p")(M), " mouth open. Cum travels from the slit onto the flat tongue and sits glossy. Gravity pulls it toward ", _get(w, "p")(M), " lip."]), "face": _tmpl(["Land: ", _get(w, "p")(M), " face. First contact cheek or lip. Next pulses streak nose and the other cheek. Cum sits in raised lines, then sags to ", _get(w, "p")(M), " jaw and hangs from ", _get(w, "p")(M), " chin."]), "lips": _tmpl(["Land: ", _get(w, "p")(M), " lips. ", _get(w, "s")(M), " stays close to the head of ", _get(w, "p")(C), " cock. Cum paints both lips. A ligament stretches from lip to slit, then breaks."]), "breasts": _tmpl(["Land: ", _get(w, "p")(((B) or (M))), " breasts. Cum hits the sternum or a nipple first, then slides into the cleavage. It stays visible and sags."]), "stomach": _tmpl(["Land: ", _get(w, "p")(((B) or (M))), " stomach. Cum pools in the belly dip and runs toward the navel."]), "back": _tmpl(["Land: ", _get(w, "p")(((B) or (M))), " back. Cum lands on the lower back and the top of ", _get(w, "p")(((B) or (M))), " ass, sits, then slides."]), "ass": _tmpl(["Land: ", _get(w, "p")(((B) or (M))), " ass. Cum streaks a cheek and the cleft, then drips down the thigh."]), "hand": _tmpl(["Land: ", _get(w, "p")(M), " palm. ", _get(w, "s")(M), " holds ", _get(w, "p")(C), " cock. Cum fills the hand and leaks between ", _get(w, "p")(M), " fingers."]), "inside": _tmpl(["Land: inside ", _get(w, "o")(((((V) or (B))) or (M))), ". ", _get(w, "s")(C), " stays buried. Hips hitch with each pulse. When he eases back, viscous cum leaks around ", _get(w, "p")(C), " cock and runs down the thigh. No mid-air burst while he is inside."]), "pullout": _tmpl(["Land: first pulse still inside, then he pulls out. The rest travels from the slit onto ", _get(w, "p")(((B) or (M))), " skin. A string hangs from the head of ", _get(w, "p")(C), " cock to her body, then drops."]), "undef": "He cums. The load lands on the nearest skin or in the hole already in use."})
        text = _tmpl([_get(w, "s")(C), " cums. Only the finish. ", ((_get(land, where)) or (_get(land, "undef"))), " ", ((_get(how, finish)) or (_get(how, "pulse"))), " ", ((_get(qty, _get(cfg, "cuQty"))) or (_get(qty, "normal"))), " FLUID RULE: viscous white cum, oozing or folding, not water splash, not food, not yogurt. Cause then travel then land then settle."])
        text = _add(text, _add(_add(fLook(w, ((M) or (B)), _get(cfg, "cuLook"), C), fManHand(w, C, ((M) or (B)), "right", _get(cfg, "cuRH"))), fManHand(w, C, ((M) or (B)), "left", _get(cfg, "cuLH"))))
    if ((_eq(id, "titfuck")) or (_eq(id, "breastplay"))):
        br = _obj({"titfuck": _tmpl([_get(w, "s")(C), " slides ", _get(w, "p")(C), " cock between ", _get(w, "p")(B), " breasts. ", _get(w, "s")(B), " presses ", _get(w, "p")(B), " breasts around ", _get(w, "p")(C), " shaft with ", _get(w, "p")(B), " hands. The head of ", _get(w, "p")(C), " cock shows at ", _get(w, "p")(B), " sternum. No oral. No penetration."]), "worship": _tmpl([_get(w, "s")(T), " puts ", _get(w, "p")(T), " mouth on ", _get(w, "p")(B), " breast. ", _get(w, "p")(T), " lips and tongue work one nipple. ", _get(w, "p")(T), " hand holds the other breast. No blowjob. No penetration."]), "squeeze": _tmpl([_get(w, "s")(T), " squeezes ", _get(w, "p")(B), " breasts with both hands. ", _get(w, "p")(B), " flesh moves under ", _get(w, "p")(T), " fingers. ", _get(w, "s")(B), " arches into it. No oral. No penetration."]), "lick": _tmpl([_get(w, "s")(T), " licks ", _get(w, "p")(B), " nipple, slow. ", _get(w, "p")(T), " tongue stays on that breast. ", _get(w, "p")(T), " hand supports ", _get(w, "p")(B), " breast from below. No blowjob. No penetration."]), "reverse": _tmpl([_get(w, "s")(B), " leans ", _get(w, "p")(B), " chest toward ", _get(w, "o")(C), ". ", _get(w, "s")(C), " fucks down through ", _get(w, "p")(B), " cleavage from above. The head of ", _get(w, "p")(C), " cock shows at ", _get(w, "p")(B), " sternum. No oral. No penetration."]), "under": _tmpl([_get(w, "s")(C), " lays ", _get(w, "p")(C), " cock under ", _get(w, "p")(B), " breasts. ", _get(w, "s")(B), " presses ", _get(w, "p")(B), " breasts down onto the shaft. The shaft slides under the flesh. No oral. No penetration."]), "spit": _tmpl([_get(w, "s")(B), " spits into ", _get(w, "p")(B), " cleavage. ", _get(w, "s")(C), " slides ", _get(w, "p")(C), " cock through that wet. Spit shines on the shaft. No oral. No penetration."]), "slaphead": _tmpl([_get(w, "s")(B), " presses ", _get(w, "p")(B), " breasts around ", _get(w, "p")(C), " cock. The head of ", _get(w, "p")(C), " cock taps ", _get(w, "p")(B), " sternum on each stroke. No oral. No penetration."]), "presswalk": _tmpl([_get(w, "s")(B), " walks ", _get(w, "p")(B), " breasts up and down ", _get(w, "p")(C), " shaft with both hands. Long slide, then back. No oral. No penetration."]), "nipplesuck": _tmpl([_get(w, "s")(T), " sucks one of ", _get(w, "p")(B), " nipples. ", _get(w, "p")(T), " hand holds the other breast. No blowjob. No penetration."]), "facepress": _tmpl([_get(w, "s")(T), " presses ", _get(w, "p")(T), " face between ", _get(w, "p")(B), " breasts. ", _get(w, "s")(B), " holds ", _get(w, "p")(T), " head there. No blowjob. No penetration."]), "oil": _tmpl([_get(w, "p")(B), " breasts are slick. ", _get(w, "s")(C), " slides ", _get(w, "p")(C), " cock between them slow. Skin shine only. No oral. No penetration."]), "holdout": _tmpl([_get(w, "s")(B), " holds ", _get(w, "p")(B), " breasts out toward ", _get(w, "o")(C), " with both hands. ", _get(w, "s")(C), " may put ", _get(w, "p")(C), " cock or ", _get(w, "p")(C), " mouth there. No penetration."]), "sideboob": _tmpl(["Side-on. ", _get(w, "s")(C), " slides ", _get(w, "p")(C), " cock along one of ", _get(w, "p")(B), " breasts. ", _get(w, "s")(B), " presses that breast in with one hand. No oral. No penetration."])})
        if _eq(_get(cfg, "brKind"), "undef"):
            text = _tmpl([_get(w, "s")(((B) or (T))), " works ", _get(w, "p")(((B) or (T))), " breasts around ", _get(w, "p")(C), " cock or ", _get(w, "p")(T), " mouth on a nipple. No oral on his cock. No penetration."])
        else:
            if _get(br, _get(cfg, "brKind")):
                text = _add(_add(pos, " "), _get(br, _get(cfg, "brKind")))
        text = _add(text, _add(_add(fLook(w, ((B) or (T)), _get(cfg, "brLook"), C), fManHand(w, C, ((B) or (T)), "right", _get(cfg, "brRH"))), fManHand(w, C, ((B) or (T)), "left", _get(cfg, "brLH"))))
    if ((_eq(id, "piv")) or (_eq(id, "anal"))):
        hole = ((_tmpl([_get(w, "p")(B), " ass"])) if (_eq(_get(cfg, "sxKind"), "anal")) else (_tmpl([_get(w, "p")(((V) or (B))), " pussy"])))
        kindWord = (("anal") if (_eq(_get(cfg, "sxKind"), "anal")) else ("vaginal"))
        text = _add(((_add(pos, " ")) if (pos) else ("")), _tmpl([_get(w, "s")(((C) or (T))), " fucks ", _get(w, "o")(B), " ", kindWord, ". ", _get(w, "p")(((C) or (T))), " cock is in ", hole, ". ", _get(w, "s")(B), " takes ", _get(w, "o")(((C) or (T))), ". Only this ", kindWord, " act. No oral."]))
        bounce = _obj({"none": _tmpl([" ", _get(w, "s")(B), " barely moves. ", _get(w, "p")(B), " body stays planted. Almost no bounce."]), "small": _tmpl([" ", _get(w, "s")(B), " bounces a little. ", _get(w, "p")(B), " breasts and ", _get(w, "p")(B), " ass shift a short way and drop back. Soft jiggle only."]), "medium": _tmpl([" ", _get(w, "s")(B), " bounces with each thrust. ", _get(w, "p")(B), " breasts and ", _get(w, "p")(B), " ass lift and fall a clear amount. Skin ripples, then settles, then lifts again."]), "hard": _tmpl([" ", _get(w, "s")(B), " bounces hard. ", _get(w, "p")(B), " breasts slap and rebound. ", _get(w, "p")(B), " ass and ", _get(w, "p")(B), " thighs shake on every hit. The bounce is big and readable."])})
        text = _add(text, ((_get(bounce, _get(cfg, "sxBounce"))) or (_get(bounce, "medium"))))
        text = _add(text, _add(_add(fLook(w, ((B) or (T)), _get(cfg, "sxLook"), C), fManHand(w, C, ((B) or (T)), "right", _get(cfg, "sxRH"))), fManHand(w, C, ((B) or (T)), "left", _get(cfg, "sxLH"))))
    m2 = pickMale2(scene)
    f2 = pickFemale2(scene)
    text = _add(text, male2Line(w, scene, m2, id, cfg, shot))
    text = _add(text, female2Line(w, scene, f2, id, cfg, shot))
    text = _add(text, extraWatchLine(cfg))
    if ((((X) and (_neq(X, m2)))) and ((not (_includes(_arr(["spitroast", "dp", "twoOnOneOral", "rideAndSit", "watch"]), id))))):
        if _eq(_get(_get(S, "cfg"), "frameWho"), "off"):
            text = _add(text, _tmpl([" ", _get(w, "s")(X), " stays offscreen."]))
        else:
            if _eq(_get(_get(S, "cfg"), "frameWho"), "main"):
                text = _add(text, _tmpl([" ", _get(w, "s")(X), " is only a hand at the edge."]))
            else:
                text = _add(text, _tmpl([" ", _get(w, "s")(X), " stays in frame and does not start a second sex act."]))
    if ((((_get(shot, "hands")) and (((_eq(id, "bj")) or (_eq(id, "hj")))))) and (M)):
        text = _add(text, _tmpl([" ", _get(w, "p")(M), " hand stays on ", _get(w, "p")(C), " shaft. Same act."]))
    if ((((_get(shot, "hands")) and (((_eq(id, "piv")) or (_eq(id, "anal")))))) and (T)):
        text = _add(text, _tmpl([" ", _get(w, "p")(T), " hands stay on ", _get(w, "p")(B), " hips. Same act."]))
    if ((_get(shot, "rough")) and (((((_eq(id, "piv")) or (_eq(id, "anal")))) or (_eq(id, "bj"))))):
        text = _add(text, _tmpl([" ", _get(w, "p")(T), " fist is in ", _get(w, "p")(B), " hair. Same act. No second sex."]))
    if _eq(ph, "finish"):
        text = _add(text, _add(" ", namedFinish(scene, shot, w)))
    if ((_neq(_get(cfg, "useMood"), False)) and (_get(cfg, "mood"))):
        who = ((((M) or (B))) or (T))
        her = _get(w, "p")(who)
        she = _get(w, "s")(who)
        moodLine = _obj({"calm": _tmpl([" MOOD calm, readable on ", her, " face. ", her, " brows stay even. ", her, " eyes stay open and still. ", her, " mouth is soft, not tight. ", she, " moves slow and small, even pace, no sudden jerks."]), "shy": _tmpl([" MOOD shy, readable on ", her, " face. ", her, " brows lift a little. ", her, " eyes flick away then back. ", her, " mouth stays small. ", she, " hesitates on the first move, then stays in the act with short careful motion."]), "eager": _tmpl([" MOOD eager, readable on ", her, " face. ", her, " brows lift. ", her, " eyes stay wide on the act. ", her, " mouth opens for the motion. ", she, " leans in first and meets the pace, no delay."]), "hungry": _tmpl([" MOOD hungry, readable on ", her, " face. ", her, " brows pull in. ", her, " eyes stay locked on the act. ", her, " mouth stays open. ", she, " pulls closer and keeps a greedy repeating motion, no pause."]), "playful": _tmpl([" MOOD playful, readable on ", her, " face. ", her, " brows tick up. ", her, " eyes tease, then look back at the act. ", her, " mouth almost smiles. ", she, " breaks the rhythm once on purpose, then returns to the same act."]), "needy": _tmpl([" MOOD needy, readable on ", her, " face. ", her, " brows pinch. ", her, " eyes stay wet-looking without tears. ", her, " mouth stays open. ", she, " pulls in and does not ease off. Motion stays tight and repeating."]), "intense": _tmpl([" MOOD intense, readable on ", her, " face. ", her, " brows knit. ", her, " eyes stay hard on the act. ", her, " jaw is set. ", she, " moves tight and controlled. No extra play. No wasted motion."]), "spaced": _tmpl([" MOOD spaced out, readable on ", her, " face. ", her, " brows are slack. ", her, " eyes are unfocused, slow to track. ", her, " mouth hangs a little open. ", she, " moves late and loose, a beat behind the pace."]), "tired": _tmpl([" MOOD tired, readable on ", her, " face. ", her, " lids are heavy. ", her, " brows droop. ", her, " mouth stays slack. ", she, " still does the act, but the motion is heavy and slow."]), "sweet": _tmpl([" MOOD sweet, readable on ", her, " face. ", her, " brows stay soft. ", her, " eyes stay kind on the other body. ", her, " mouth is easy. ", she, " moves gentle and even, no snap."]), "brat": _tmpl([" MOOD bratty, readable on ", her, " face. ", her, " brows lift like a challenge. ", her, " eyes test him. ", her, " mouth smirks. ", she, " slows or pulls the pace on purpose, then gives the act back."]), "focused": _tmpl([" MOOD focused, readable on ", her, " face. ", her, " brows are still. ", her, " eyes stay on the work. ", her, " mouth is set. ", she, " keeps a steady work rhythm only. No tease."]), "drunk": _tmpl([" MOOD loose, readable on ", her, " face. ", her, " brows lag. ", her, " eyes blink slow. ", her, " mouth is slack. ", she, " moves unsteady, delayed, still on the same act."]), "scared": _tmpl([" MOOD nervous, readable on ", her, " face. ", her, " brows lift and stay high. ", her, " eyes are wide and dart. ", her, " mouth is tight. ", she, " uses short tight moves, then stays on the act."]), "proud": _tmpl([" MOOD showing off, readable on ", her, " face. ", her, " chin lifts. ", her, " eyes hold the camera or him. ", her, " mouth is composed. ", she, " holds a pose between moves on purpose."]), "angry": _tmpl([" MOOD rough heat, readable on ", her, " face. ", her, " brows slam down. ", her, " eyes stay hard. ", her, " mouth is a grimace. ", she, " uses hard sharp moves, no softness."]), "sleepy": _tmpl([" MOOD sleepy, readable on ", her, " face. ", her, " lids keep dropping. ", her, " brows are slack. ", her, " mouth is half open. ", she, " moves slow and drooping, still in the act."]), "smug": _tmpl([" MOOD smug, readable on ", her, " face. ", her, " brows sit high. ", her, " eyes look pleased. ", her, " mouth holds a small smirk. ", she, " moves slow and controlled like ", she, " sets the pace."]), "lost": _tmpl([" MOOD lost in it, readable on ", her, " face. ", her, " brows go slack. ", her, " eyes roll or lose focus. ", her, " mouth stays open. ", she, " keeps an automatic rolling motion, no extra thought."]), "teary": _tmpl([" MOOD overwhelmed, readable on ", her, " face. ", her, " brows pinch. ", her, " eyes shine and blink hard. ", her, " mouth shakes on the breath. ", she, " hitches, then stays on the same act."]), "giggle": _tmpl([" MOOD giggly, readable on ", her, " face. ", her, " eyes crease. ", her, " mouth breaks into a short laugh shape. ", she, " loses the rhythm for one beat, then returns to the same act."]), "unwilling": _tmpl([" MOOD unwilling, readable on ", her, " face. ", her, " brows pull tight. ", her, " eyes look away or shut. ", her, " mouth is a hard line, then a held breath. ", she, " turns ", her, " face aside. ", her, " body stays in the act but the motion is resisting: short, stiff, late, like ", she, " does not give the pace."]), "veryunwilling": _tmpl([" MOOD very unwilling, readable on ", her, " face. ", her, " brows slam down. ", her, " eyes squeeze shut or stare off, wide and hard. ", her, " mouth is clenched, then a short sound of protest. ", she, " twists ", her, " face away and keeps it away. ", her, " body fights the motion: she pulls back, she stiffens, she tries to close. The act still happens because he holds the shape. She does not give the pace."])})
        text = _add(text, ((_get(moodLine, _get(cfg, "mood"))) or (_get(moodLine, "calm"))))
    faceKey = _get(_obj({"introF": _get(cfg, "inFace"), "teaseF": _get(cfg, "teFace"), "hj": _get(cfg, "hjFace"), "bj": _get(cfg, "bjFace"), "titfuck": _get(cfg, "brFace"), "breastplay": _get(cfg, "brFace"), "piv": _get(cfg, "sxFace"), "anal": _get(cfg, "sxFace"), "cumF": _get(cfg, "cuFace")}), id)
    if ((((faceKey) and (_neq(faceKey, "off")))) and (_neq(faceKey, "any"))):
        text = _add(text, faceLine(w, ((((M) or (B))) or (T)), faceKey, _eq(id, "bj")))
    text = _add(text, relateLine(w, scene, cfg))
    text = _add(text, sizeFitLine(w, scene, id, cfg))
    text = _add(text, bodyInteractLine(w, scene, id, cfg))
    text = _add(text, forcedActLine(w, scene, id, cfg))
    return _trim(_replace(_add(formatBeat(id, cfg), text), _R("\\s+", "g"), " "))

def sizeFitLine(w=None, scene=None, id=None, cfg=None):
    if (not (cfg)):
        return ""
    len = _get(cfg, "manLen")
    girth = _get(cfg, "manGirth")
    if (((((((not (len))) or (_eq(len, "asref")))) or (_eq(len, "any")))) and ((((((not (girth))) or (_eq(girth, "asref")))) or (_eq(girth, "any"))))):
        return ""
    r = ((_get(scene, "roles")) or (_obj({})))
    her = ((((((_get(r, "mouth")) or (_get(r, "bottom")))) or (_get(r, "tits")))) or (_get(r, "top")))
    him = ((_get(r, "cock")) or (_get(r, "top")))
    if (((not (her))) or ((not (him)))):
        return ""
    g = ((_get(_obj({"thin": "very thin", "slim": "slim", "average": "average girth", "thick": "thick", "enormous": "enormous girth"}), girth)) or (""))
    l = ((_get(_obj({"tiny": "very tiny", "short": "short", "average": "average length", "long": "long", "verylong": "very long"}), len)) or (""))
    size = _join(_arr([_x for _x in (_arr([l, g])) if _x]), ", ")
    gLips = _obj({"thin": _tmpl([_get(w, "p")(her), " lips close easy around ", _get(w, "p")(him), " cock with slack. The seal is loose."]), "slim": _tmpl([_get(w, "p")(her), " lips wrap ", _get(w, "p")(him), " cock clean. A normal seal."]), "average": _tmpl([_get(w, "p")(her), " lips stretch to take ", _get(w, "p")(him), " girth and stay sealed."]), "thick": _tmpl([_get(w, "p")(her), " lips go thin and pale around ", _get(w, "p")(him), " cock. They barely meet."]), "enormous": _tmpl([_get(w, "p")(her), " lips cannot close. They stretch white around ", _get(w, "p")(him), " cock. Spit leaks at the corners."])})
    gPussy = _obj({"thin": _tmpl([_get(w, "p")(her), " pussy takes ", _get(w, "o")(him), " easy. The rim stays soft, almost no stretch."]), "slim": _tmpl([_get(w, "p")(her), " pussy wraps ", _get(w, "p")(him), " cock with a light stretch."]), "average": _tmpl([_get(w, "p")(her), " pussy stretches around ", _get(w, "p")(him), " cock. The rim is tight and wet."]), "thick": _tmpl([_get(w, "p")(her), " pussy rim is pulled wide around ", _get(w, "p")(him), " cock. The lips of ", _get(w, "p")(her), " pussy flatten on the shaft."]), "enormous": _tmpl([_get(w, "p")(her), " pussy is forced open around ", _get(w, "p")(him), " cock. The rim is white-stretched. She cannot close on it."])})
    gAss = _obj({"thin": _tmpl([_get(w, "p")(her), " anus takes ", _get(w, "o")(him), " with little gape."]), "slim": _tmpl([_get(w, "p")(her), " anus stretches a little around ", _get(w, "p")(him), " cock."]), "average": _tmpl([_get(w, "p")(her), " anus is tight around ", _get(w, "p")(him), " cock. The ring holds."]), "thick": _tmpl([_get(w, "p")(her), " anus is pulled wide. The ring is thin around ", _get(w, "p")(him), " cock."]), "enormous": _tmpl([_get(w, "p")(her), " anus is forced open. The ring cannot close. A thick gape around ", _get(w, "p")(him), " cock."])})
    lMouth = _obj({"tiny": _tmpl(["Only the head sits in ", _get(w, "p")(her), " mouth."]), "short": _tmpl([_get(w, "p")(him), " cock fills the front of ", _get(w, "p")(her), " mouth, not the throat."]), "average": _tmpl([_get(w, "p")(him), " cock reaches the back of ", _get(w, "p")(her), " tongue."]), "long": _tmpl([_get(w, "p")(him), " cock hits ", _get(w, "p")(her), " throat. ", _get(w, "s")(her), " has to work to keep it."]), "verylong": _tmpl([_get(w, "p")(him), " cock is too long for ", _get(w, "p")(her), " mouth. It drives past ", _get(w, "p")(her), " comfort. ", _get(w, "s")(her), " cannot take the base."])})
    lHole = _obj({"tiny": "Only the head is in her.", "short": "Shallow. Not buried.", "average": "A normal depth. Hips can meet.", "long": _tmpl(["Deep. ", _get(w, "p")(him), " cock runs out of room inside her."]), "verylong": _tmpl(["Too long. ", _get(w, "s")(him), " cannot bury the base. Her body stops the last inches."])})
    m2 = ((pickMale2(scene)) if (_eq(_typeof(pickMale2), "function")) else (None))
    extra = ""
    if ((m2) and (_neq(m2, him))):
        extra = _tmpl([" This size is ", _get(w, "p")(him), " cock. ", _get(w, "s")(m2), " is a different cock. Do not copy this girth onto ", _get(w, "o")(m2), "."])
    if ((_eq(id, "bj")) or (((_eq(id, "cumF")) and (((((((_eq(_get(cfg, "cumWhere"), "mouth")) or (_eq(_get(cfg, "cumWhere"), "swallow")))) or (_eq(_get(cfg, "cumWhere"), "tongue")))) or (_eq(_get(cfg, "cumWhere"), "lips"))))))):
        return _tmpl([" FIT: ", size, ". ", ((_get(gLips, girth)) or ("")), " ", ((_get(lMouth, len)) or ("")), extra])
    if ((_eq(id, "titfuck")) or (_eq(id, "breastplay"))):
        return _tmpl([" FIT: ", size, ". ", ((_tmpl([_get(w, "p")(her), " breasts cannot hide ", _get(w, "p")(him), " cock. The head stays in sight."])) if (((_eq(girth, "enormous")) or (_eq(girth, "thick")))) else (_tmpl([_get(w, "p")(him), " cock slides between ", _get(w, "p")(her), " breasts at that size."]))), extra])
    if _eq(id, "hj"):
        return _tmpl([" FIT: ", size, ". ", _get(w, "p")(her), " fist works ", _get(w, "p")(him), " cock at that size. ", ((_tmpl([_get(w, "p")(her), " fingers cannot close around him."])) if (((_eq(girth, "enormous")) or (_eq(girth, "thick")))) else (_tmpl([_get(w, "p")(her), " hand wraps him."]))), " No mouth.", extra])
    if _eq(id, "anal"):
        return _tmpl([" FIT: ", size, ". ", ((_get(gAss, girth)) or ("")), " ", ((_get(lHole, len)) or ("")), extra])
    if ((_eq(id, "piv")) or (((_eq(id, "cumF")) and (((_eq(_get(cfg, "cumWhere"), "inside")) or (_eq(_get(cfg, "cumWhere"), "pullout"))))))):
        return _tmpl([" FIT: ", size, ". ", ((_get(gPussy, girth)) or ("")), " ", ((_get(lHole, len)) or ("")), extra])
    if _eq(id, "cumF"):
        return _tmpl([" FIT: ", size, ". ", ((((_get(gLips, girth)) or (_get(gPussy, girth)))) or ("")), extra])
    return ""

def bodyInteractLine(w=None, scene=None, id=None, cfg=None):
    if (not (cfg)):
        return ""
    r = ((_get(scene, "roles")) or (_obj({})))
    her = ((((((_get(r, "mouth")) or (_get(r, "bottom")))) or (_get(r, "tits")))) or (_get(r, "top")))
    him = ((_get(r, "cock")) or (_get(r, "top")))
    bits = _arr([])
    mb = ((_get(cfg, "manBody")) if (_neq(_get(cfg, "useMan"), False)) else (""))
    ml = ((_get(cfg, "manLook")) if (_neq(_get(cfg, "useMan"), False)) else (""))
    fb = ((_get(cfg, "fFrame")) if (_neq(_get(cfg, "useFem"), False)) else (""))
    fbr = ((_get(cfg, "fBreast")) if (_neq(_get(cfg, "useFem"), False)) else (""))
    fa = ((_get(cfg, "fAss")) if (_neq(_get(cfg, "useFem"), False)) else (""))
    fh = ((_get(cfg, "fHeight")) if (_neq(_get(cfg, "useFem"), False)) else (""))
    if ((him) and (_eq(mb, "obese"))):
        _push(bits, _tmpl([_get(w, "s")(him), " is very large and very fat. Heavy hanging belly. Thick rolls. Real weight. ", _get(w, "p")(him), " belly sits on her when he is close. His thighs are huge. The surface takes his weight."]))
        if ((_eq(id, "piv")) or (_eq(id, "anal"))):
            _push(bits, _tmpl([_get(w, "p")(him), " belly slaps ", _get(w, "p")(her), " body on the thrust. She feels the mass, not just the cock."]))
        if ((((_eq(id, "bj")) or (_eq(id, "titfuck")))) or (_eq(id, "breastplay"))):
            _push(bits, _tmpl([_get(w, "p")(him), " belly is in front of her face or chest. Soft fat, not a flat stomach."]))
    else:
        if ((him) and (_eq(mb, "fat"))):
            _push(bits, _tmpl([_get(w, "s")(him), " is fat. Soft thick belly, heavy chest, thick arms. Weight on her when he leans in."]))
            if ((_eq(id, "piv")) or (_eq(id, "anal"))):
                _push(bits, _tmpl([_get(w, "p")(him), " soft belly presses ", _get(w, "o")(her), " on each thrust."]))
        else:
            if ((him) and (_eq(mb, "skinny"))):
                _push(bits, _tmpl([_get(w, "s")(him), " is skinny. Narrow waist, little fat, lean arms. Little body weight on her. Hip bones show."]))
            else:
                if ((him) and (_eq(mb, "muscular"))):
                    _push(bits, _tmpl([_get(w, "s")(him), " is muscular. Thick chest and arms. Tight stomach. Hard weight when he holds her, not soft fat."]))
                    if ((_eq(id, "piv")) or (_eq(id, "anal"))):
                        _push(bits, _tmpl([_get(w, "p")(him), " hard stomach hits ", _get(w, "p")(her), " body, not a soft belly."]))
                else:
                    if ((him) and (_eq(mb, "stocky"))):
                        _push(bits, _tmpl([_get(w, "s")(him), " is stocky. Short thick torso, wide shoulders, heavy limbs. Dense weight, not tall."]))
    if ((him) and (_eq(ml, "ugly"))):
        _push(bits, _tmpl([_get(w, "p")(him), " face is ugly: rough, uneven, not handsome."]))
    if ((him) and (_eq(ml, "handsome"))):
        _push(bits, _tmpl([_get(w, "p")(him), " face is handsome, clear features."]))
    if ((him) and (_eq(ml, "rough"))):
        _push(bits, _tmpl([_get(w, "p")(him), " face is rough, hard, lined."]))
    ms = ((_get(cfg, "manSkin")) if (_neq(_get(cfg, "useMan"), False)) else (""))
    skinW = _obj({"pale": "pale white skin", "fair": "fair skin", "light": "light skin", "olive": "olive skin", "tan": "tan skin", "brown": "brown skin", "dark": "dark skin", "deep": "deep dark skin"})
    if ((him) and (_get(skinW, ms))):
        _push(bits, _tmpl([_get(w, "p")(him), " skin is ", _get(skinW, ms), ". Same color on his face, chest, cock and hands."]))
    ageM = _obj({"18": _tmpl([_get(w, "s")(him), " is 18, a young adult man. Smooth young-adult face. Adult body."]), "20": _tmpl([_get(w, "s")(him), " is in his early 20s. Young adult man. Fresh adult face."]), "25": _tmpl([_get(w, "s")(him), " is in his mid 20s. Adult man. Settled young-adult face."]), "30": _tmpl([_get(w, "s")(him), " is in his 30s. Adult man. Light lines. Full grown body."]), "40": _tmpl([_get(w, "s")(him), " is in his 40s. Mature adult man. Age lines. Not young."]), "50": _tmpl([_get(w, "s")(him), " is in his 50s. Older adult man. Deeper lines."]), "60": _tmpl([_get(w, "s")(him), " is in his 60s. Senior adult man. Lined skin. Older body."]), "70": _tmpl([_get(w, "s")(him), " is in his 70s. Old adult man. Thin aged skin."]), "80": _tmpl([_get(w, "s")(him), " is in his 80s. Elderly adult man. Deep wrinkles. Old body."]), "90": _tmpl([_get(w, "s")(him), " is 90. Grandpa. Very old adult man. Heavy wrinkles. Frail old body."])})
    ageF = _obj({"18": _tmpl([_get(w, "s")(her), " is 18, a young adult female. Smooth young-adult face. Adult body."]), "20": _tmpl([_get(w, "s")(her), " is in her early 20s. Young adult female. Fresh adult face."]), "25": _tmpl([_get(w, "s")(her), " is in her mid 20s. Adult female. Settled young-adult face."]), "30": _tmpl([_get(w, "s")(her), " is in her 30s. Adult female. Light lines. Full grown body."]), "40": _tmpl([_get(w, "s")(her), " is in her 40s. Mature adult female. Age lines. Not young."]), "50": _tmpl([_get(w, "s")(her), " is in her 50s. Older adult female. Deeper lines."]), "60": _tmpl([_get(w, "s")(her), " is in her 60s. Senior adult female. Lined skin. Older body."]), "70": _tmpl([_get(w, "s")(her), " is in her 70s. Old adult female. Thin aged skin."]), "80": _tmpl([_get(w, "s")(her), " is in her 80s. Elderly adult female. Deep wrinkles. Old body."]), "90": _tmpl([_get(w, "s")(her), " is 90. Granny. Very old adult female. Heavy wrinkles. Frail old body."])})
    if ((((him) and (_neq(_get(cfg, "useMan"), False)))) and (_get(ageM, _get(cfg, "manAge")))):
        _push(bits, _get(ageM, _get(cfg, "manAge")))
    if ((((her) and (_neq(_get(cfg, "useFem"), False)))) and (_get(ageF, _get(cfg, "fAge")))):
        _push(bits, _get(ageF, _get(cfg, "fAge")))
    if ((her) and (_eq(fb, "obese"))):
        _push(bits, _tmpl([_get(w, "s")(her), " is obese. Very heavy frame, thick rolls, large belly, thick arms and thighs. Real weight. Flesh moves when she moves."]))
        if ((((_eq(id, "piv")) or (_eq(id, "anal")))) or (_eq(id, "bj"))):
            _push(bits, _tmpl([_get(w, "p")(her), " belly and thighs take space. Soft fat against him."]))
    else:
        if ((her) and (_eq(fb, "fat"))):
            _push(bits, _tmpl([_get(w, "s")(her), " is fat. Soft belly, thick thighs, heavy arms. Flesh jiggles on the motion."]))
        else:
            if ((her) and (_eq(fb, "petite"))):
                _push(bits, _tmpl([_get(w, "s")(her), " is very petite. Small frame, short torso, thin limbs. She looks small against him."]))
                if ((him) and (((((((_eq(mb, "obese")) or (_eq(mb, "fat")))) or (_eq(mb, "stocky")))) or (_eq(mb, "muscular"))))):
                    _push(bits, "Size gap: he covers her. His body is much larger than hers.")
            else:
                if ((her) and (_eq(fb, "slim"))):
                    _push(bits, _tmpl([_get(w, "s")(her), " is slim. Narrow waist, little fat, light on him."]))
                else:
                    if ((her) and (_eq(fb, "thick"))):
                        _push(bits, _tmpl([_get(w, "s")(her), " is thick. Wide hips, heavy thighs, soft waist. Meat on the thrust."]))
    if ((her) and (_eq(fbr, "huge"))):
        _push(bits, ((_tmpl([_get(w, "p")(her), " breasts are huge as shape under her clothes. Fabric stays on. Not bare."])) if (_neq(_get(cfg, "fClothed"), False)) else (_tmpl([_get(w, "p")(her), " breasts are huge and heavy. They swing and flatten when she moves or when he presses them."]))))
    else:
        if ((her) and (_eq(fbr, "large"))):
            _push(bits, ((_tmpl([_get(w, "p")(her), " breasts are large as shape under her clothes. Fabric stays on."])) if (_neq(_get(cfg, "fClothed"), False)) else (_tmpl([_get(w, "p")(her), " breasts are large. Clear bounce and weight."]))))
        else:
            if ((her) and (_eq(fbr, "flat"))):
                _push(bits, ((_tmpl([_get(w, "p")(her), " chest is very small and flat under her clothes."])) if (_neq(_get(cfg, "fClothed"), False)) else (_tmpl([_get(w, "p")(her), " chest is very small and flat. Almost no bounce."]))))
            else:
                if ((her) and (_eq(fbr, "small"))):
                    _push(bits, ((_tmpl([_get(w, "p")(her), " breasts are small as shape under her clothes."])) if (_neq(_get(cfg, "fClothed"), False)) else (_tmpl([_get(w, "p")(her), " breasts are small. Little bounce."]))))
    if ((her) and (_eq(fa, "huge"))):
        _push(bits, ((_tmpl([_get(w, "p")(her), " ass is huge as shape under her clothes. Fabric stays on."])) if (_neq(_get(cfg, "fClothed"), False)) else (_tmpl([_get(w, "p")(her), " ass is huge and heavy. It slaps and spreads."]))))
    else:
        if ((her) and (_eq(fa, "big"))):
            _push(bits, ((_tmpl([_get(w, "p")(her), " ass is big as shape under her clothes."])) if (_neq(_get(cfg, "fClothed"), False)) else (_tmpl([_get(w, "p")(her), " ass is big. It moves on the thrust."]))))
        else:
            if ((her) and (_eq(fa, "flat"))):
                _push(bits, ((_tmpl([_get(w, "p")(her), " ass is flat under her clothes."])) if (_neq(_get(cfg, "fClothed"), False)) else (_tmpl([_get(w, "p")(her), " ass is flat. Little meat."]))))
    if ((her) and (_eq(fh, "tiny"))):
        _push(bits, _tmpl([_get(w, "s")(her), " is very short. He looks tall over her."]))
    else:
        if ((her) and (_eq(fh, "giant"))):
            _push(bits, _tmpl([_get(w, "s")(her), " is giant-tall next to him."]))
        else:
            if ((((her) and (_eq(fh, "tall")))) and (him)):
                _push(bits, _tmpl([_get(w, "s")(her), " is tall. Her body covers more of him."]))
    if (not (_len(bits))):
        return ""
    return _add(" BODY: ", _join(bits, " "))

def forcedActLine(w=None, scene=None, id=None, cfg=None):
    r = ((_get(scene, "roles")) or (_obj({})))
    her = ((((((_get(r, "mouth")) or (_get(r, "bottom")))) or (_get(r, "tits")))) or (_get(r, "top")))
    him = ((_get(r, "cock")) or (_get(r, "top")))
    if (((not (her))) or ((not (him)))):
        return ""
    map = _obj({"introF": _get(cfg, "forceIntro"), "teaseF": _get(cfg, "forceTease"), "hj": _get(cfg, "forceHj"), "bj": _get(cfg, "forceBj"), "titfuck": _get(cfg, "forceBreast"), "breastplay": _get(cfg, "forceBreast"), "piv": _get(cfg, "forceSex"), "anal": _get(cfg, "forceSex"), "cumF": _get(cfg, "forceCum")})
    if (not (_get(map, id))):
        return ""
    lines = _obj({"introF": _tmpl([" FORCED: ", _get(w, "s")(him), " grips ", _get(w, "p")(her), " arm or waist and keeps ", _get(w, "o")(her), " in place. ", _get(w, "s")(her), " pulls back. ", _get(w, "s")(her), " does not want this. No sex yet. Same SFW beat, held against her will."]), "teaseF": _tmpl([" FORCED: ", _get(w, "s")(him), " pulls ", _get(w, "p")(her), " clothes. ", _get(w, "s")(her), " tries to cover and twist away. ", _get(w, "s")(her), " does not want the tease. He keeps the fabric moved. No blowjob. No penetration."]), "hj": _tmpl([" FORCED SEX, forced handjob. ", _get(w, "s")(him), " keeps ", _get(w, "p")(her), " hand on ", _get(w, "p")(him), " cock. ", _get(w, "s")(her), " tries to pull the fist off. ", _get(w, "s")(her), " does not want to stroke him. He keeps her hand moving. No mouth. No penetration."]), "bj": _tmpl([" FORCED SEX, forced blowjob. ", _get(w, "s")(him), " holds ", _get(w, "p")(her), " head on ", _get(w, "p")(him), " cock. ", _get(w, "s")(her), " tries to pull off. ", _get(w, "p")(her), " hands push his hips. ", _get(w, "s")(her), " does not want ", _get(w, "p")(him), " cock in ", _get(w, "p")(her), " mouth. He keeps her mouth on it. Same blowjob only. No second sex."]), "titfuck": _tmpl([" FORCED SEX, forced breastjob. ", _get(w, "s")(him), " pins ", _get(w, "p")(her), " breasts around ", _get(w, "p")(him), " cock. ", _get(w, "s")(her), " twists her chest away. ", _get(w, "s")(her), " does not want this. He keeps her chest there. No oral. No penetration."]), "breastplay": _tmpl([" FORCED: ", _get(w, "s")(him), " holds ", _get(w, "p")(her), " breasts and does not let go. ", _get(w, "s")(her), " tries to cover. ", _get(w, "s")(her), " does not want his mouth or hands there."]), "piv": _tmpl([" FORCED SEX. ", _get(w, "s")(him), " holds ", _get(w, "o")(her), " down in this position and keeps ", _get(w, "p")(him), " cock in her. ", _get(w, "s")(her), " tries to crawl off or close ", _get(w, "p")(her), " legs. ", _get(w, "s")(her), " does not want the fuck. He does not pull out. Same one sex act."]), "anal": _tmpl([" FORCED SEX, forced anal. ", _get(w, "s")(him), " holds ", _get(w, "p")(her), " hips and keeps ", _get(w, "p")(him), " cock in ", _get(w, "p")(her), " ass. ", _get(w, "s")(her), " tries to pull forward. ", _get(w, "s")(her), " does not want it in her ass. He keeps her there. Same anal only."]), "cumF": _tmpl([" FORCED: ", _get(w, "s")(him), " holds ", _get(w, "o")(her), " in place for the cum. ", _get(w, "s")(her), " tries to turn away. ", _get(w, "s")(her), " does not want the load. He does not let her leave the finish."])})
    return ((_get(lines, id)) or (""))

def namedFinish(scene=None, shot=None, w=None):
    w = ((w) or (speak()))
    r = _get(scene, "roles")
    key = ((None) if (((_eq(_get(_get(S, "cfg"), "finish"), "any")) or (_eq(_get(_get(S, "cfg"), "finish"), "none")))) else (_get(_get(S, "cfg"), "finish")))
    if ((_neq(_get(shot, "phase"), "finish")) and (_eq(_get(_get(S, "cfg"), "mode"), "seq"))):
        return ""
    if _eq(key, "creampie"):
        return _tmpl([_get(w, "s")(_get(r, "cock")), " cums inside ", _get(w, "o")(((_get(r, "pussy")) or (_get(r, "bottom")))), " and stays there."])
    if _eq(key, "pullout"):
        return _tmpl([_get(w, "s")(_get(r, "cock")), " pulls out and cums on ", _get(w, "o")(((_get(r, "pussy")) or (_get(r, "bottom")))), "."])
    if _eq(key, "facial"):
        return _tmpl([_get(w, "s")(_get(r, "cock")), " cums on ", _get(w, "p")(_get(r, "mouth")), " face."])
    if _eq(key, "swallow"):
        return _tmpl([_get(w, "s")(_get(r, "cock")), " cums in ", _get(w, "p")(_get(r, "mouth")), " mouth. ", _get(w, "s")(_get(r, "mouth")), " swallows the cum and stays on it."])
    if _eq(key, "mutual"):
        return _tmpl([_get(w, "s")(((_get(r, "pussy")) or (_get(r, "bottom")))), " cums. ", _get(w, "s")(((_get(r, "cock")) or (_get(r, "mouth")))), " cums too."])
    return ""

def cameraLine(shot=None):
    c = _get(shot, "cam")
    if (not (c)):
        return ""
    if _get(c, "refLock"):
        return "CAMERA FROM <Picture 1>. Same distance as the reference still. Same angle. Same height. Same side of her. Do not push in. Do not pull out. Do not orbit. Do not cut to a new view. Only bodies move. Category camera selects are off for this shot."
    bits = _arr([_tmpl(["Camera distance: ", ((_get(DIST_NAME, _get(c, "d"))) or (_get(c, "d")))])])
    if _get(c, "ang"):
        _push(bits, _add("Camera angle: ", _get(c, "ang")))
    if _get(c, "framing"):
        _push(bits, _get(c, "framing"))
    mv = _lower(((_get(c, "move")) or ("")))
    if ((_test(_R("static|locked-off|locked off", ""), mv)) or (_get(_get(S, "cfg"), "lockStatic"))):
        _push(bits, "Camera does not move.")
    else:
        _push(bits, _add(_add("Camera moves: ", _get(c, "move")), "."))
    if _get(c, "speed"):
        _push(bits, _add(_add("Camera speed: ", _get(c, "speed")), "."))
    if _get(c, "stab"):
        _push(bits, _add(_add("Camera is ", _get(c, "stab")), "."))
    if _get(c, "lens"):
        _push(bits, _add(_add("Camera lens: ", _get(c, "lens")), "."))
    if _get(c, "follow"):
        _push(bits, _add(_add("Camera follows: ", _get(c, "follow")), "."))
    if _get(c, "lock"):
        _push(bits, _get(c, "lock"))
    if _get(c, "style"):
        _push(bits, _get(c, "style"))
    return _join(_arr([((b) if (_test(_R("[\\.!?]$", ""), b)) else (_add(b, "."))) for b in (bits)]), " ")

def extraBody():
    return ""

def fManHand(w=None, man=None, her=None, side=None, key=None):
    if (((((not (man))) or ((not (key))))) or (_eq(key, "off"))):
        return ""
    which = (("left hand") if (_eq(side, "left")) else ("right hand"))
    map = _obj({"none": _tmpl([" ", _get(w, "p")(man), " ", which, " stays at ", _get(w, "p")(man), " side."]), "hip": _tmpl([" ", _get(w, "p")(man), " ", which, " is on ", _get(w, "p")(her), " hip."]), "waist": _tmpl([" ", _get(w, "p")(man), " ", which, " is on ", _get(w, "p")(her), " waist."]), "ass": _tmpl([" ", _get(w, "p")(man), " ", which, " is on ", _get(w, "p")(her), " ass."]), "breast": _tmpl([" ", _get(w, "p")(man), " ", which, " is on ", _get(w, "p")(her), " breast."]), "thigh": _tmpl([" ", _get(w, "p")(man), " ", which, " is on ", _get(w, "p")(her), " thigh."]), "head": _tmpl([" ", _get(w, "p")(man), " ", which, " is on ", _get(w, "p")(her), " head."]), "hair": _tmpl([" ", _get(w, "p")(man), " ", which, " is in ", _get(w, "p")(her), " hair."]), "face": _tmpl([" ", _get(w, "p")(man), " ", which, " is on ", _get(w, "p")(her), " jaw."]), "shoulder": _tmpl([" ", _get(w, "p")(man), " ", which, " is on ", _get(w, "p")(her), " shoulder."]), "back": _tmpl([" ", _get(w, "p")(man), " ", which, " is on ", _get(w, "p")(her), " back."]), "cock": _tmpl([" ", _get(w, "p")(man), " ", which, " is on ", _get(w, "p")(man), " cock."]), "surface": _tmpl([" ", _get(w, "p")(man), " ", which, " is on the surface next to ", _get(w, "o")(her), "."])})
    return ((_get(map, key)) or (""))

def relateLine(w=None, scene=None, cfg=None):
    if (((((((not (cfg))) or ((not (_get(cfg, "relate")))))) or (_eq(_get(cfg, "relate"), "off")))) or (_eq(_get(cfg, "relate"), "any"))):
        return ""
    r = ((_get(scene, "roles")) or (_obj({})))
    her = ((((((_get(r, "mouth")) or (_get(r, "bottom")))) or (_get(r, "tits")))) or (_get(r, "top")))
    him = ((_get(r, "cock")) or (_get(r, "top")))
    map = _obj({"strangers": " RELATE strangers. They just met. No pet names. Hands are new on each other. A little stiff, then the act.", "couple": " RELATE couple. They already know each other's bodies. Easy hands. Familiar mouth. They look like they have done this.", "married": " RELATE married. Wedding-familiar. They touch like they own the habit. No stranger nerves.", "ex": " RELATE exes. Old heat. They know the body and still fight it. A sharp look, then the act.", "dad": " RELATE adult father and adult daughter. Both 18 or older. He is her dad. She is his daughter. The act stays. She may say dad. He treats her as his girl. Not a child. Adult bodies only.", "mom": " RELATE adult mother and adult son. Both 18 or older. She is his mom. He is her son. The act stays. He may say mom. She treats him as her boy. Not a child. Adult bodies only.", "brother": " RELATE adult brother and adult sister. Both 18 or older. He is her brother. She is his sister. The act stays. Sibling heat, not a child. Adult bodies only.", "sister": " RELATE adult sister and adult brother. Both 18 or older. She is his sister. He is her brother. The act stays. Sibling heat, not a child. Adult bodies only."})
    return ((_get(map, _get(cfg, "relate"))) or (""))

def faceLine(w=None, who=None, key=None, oral=None):
    if (((((((not (who))) or ((not (key))))) or (_eq(key, "off")))) or (_eq(key, "any"))):
        return ""
    her = _get(w, "p")(who)
    she = _get(w, "s")(who)
    face = _obj({"cold": _tmpl([" FACE cold. ", her, " mouth stays a hard line. No moan. ", her, " eyes stay flat. ", her, " face does not open for pleasure."]), "flat": _tmpl([" FACE almost nothing. ", her, " mouth barely moves. No moan. ", her, " eyes stay even."]), "held": _tmpl([" FACE holding it in. ", her, " lips press. ", her, " jaw is tight. A sound stays in ", her, " throat. ", she, " does not let the mouth open wide."]), "warm": _tmpl([" FACE warm. ", her, " mouth parts. A soft moan. ", her, " brows lift a little."]), "moan": _tmpl([" FACE moan. ", her, " mouth opens. A clear moan. ", her, " brows pinch. ", her, " eyes go soft."]), "loud": _tmpl([" FACE loud moan. ", her, " mouth stays open. The moan is loud. ", her, " brows knit. ", her, " jaw drops."]), "gasp": _tmpl([" FACE gasp. ", her, " mouth snaps open. A sharp inhale. ", her, " eyes widen. Then the mouth stays open."]), "cryout": _tmpl([" FACE crying out. ", her, " mouth opens wide. A cry on the breath. ", her, " brows slam. ", her, " eyes squeeze."]), "scream": _tmpl([" FACE screaming. ", her, " mouth is wide. A scream. ", her, " eyes squeeze shut or fly open. ", her, " face is all mouth and sound."]), "orgasm": _tmpl([" FACE orgasming. ", her, " mouth hangs open. The sound breaks. ", her, " eyes roll or squeeze. ", her, " face shakes on the peak. ", she, " cannot hold a still mouth."])})
    faceOral = _obj({"cold": _tmpl([" FACE cold. Around ", her, " mouth on him there is no moan. ", her, " eyes stay flat. ", her, " brows do not lift."]), "flat": _tmpl([" FACE almost nothing. No moan around his cock. ", her, " eyes stay even."]), "held": _tmpl([" FACE holding it in. A sound stays in ", her, " throat around his cock. ", her, " brows pinch. ", she, " does not let a moan out."]), "warm": _tmpl([" FACE warm. A soft moan in ", her, " throat around his cock. ", her, " brows lift a little."]), "moan": _tmpl([" FACE moan. A moan leaks around ", her, " lips on him. ", her, " brows pinch. ", her, " eyes go soft."]), "loud": _tmpl([" FACE loud moan. A loud moan around ", her, " lips on him. ", her, " brows knit."]), "gasp": _tmpl([" FACE gasp. ", she, " pulls off just enough to gasp, mouth open, then returns. ", her, " eyes widen."]), "cryout": _tmpl([" FACE crying out. ", she, " breaks the seal to cry out, mouth wide, then the act continues."]), "scream": _tmpl([" FACE screaming. ", her, " mouth leaves him for a scream, wide open, then she can return. ", her, " eyes squeeze."]), "orgasm": _tmpl([" FACE orgasming. ", her, " mouth shakes on him or comes off. The sound breaks. ", her, " eyes roll or squeeze. ", she, " cannot hold a still face."])})
    return ((_get(((faceOral) if (oral) else (face)), key)) or (""))

def fLook(w=None, who=None, key=None, C=None):
    if (((not (who))) or ((not (key)))):
        return ""
    map = _obj({"cam": _tmpl([" ", _get(w, "s")(who), " looks at camera. ", _get(w, "p")(who), " eyes stay on the lens."]), "him": _tmpl([" ", _get(w, "s")(who), " looks at ", _get(w, "o")(((C) or (who))), ". ", _get(w, "p")(who), " eyes stay on ", _get(w, "p")(((C) or (who))), " face."]), "up": _tmpl([" ", _get(w, "s")(who), " looks up at ", _get(w, "o")(((C) or (who))), "."]), "cock": _tmpl([" ", _get(w, "s")(who), " looks at ", _get(w, "p")(((C) or (who))), " cock."]), "down": _tmpl([" ", _get(w, "s")(who), " looks down."]), "shut": _tmpl([" ", _get(w, "p")(who), " eyes stay shut."]), "side": _tmpl([" ", _get(w, "s")(who), " looks to the side. ", _get(w, "p")(who), " face turns away from camera a little."]), "back": _tmpl([" ", _get(w, "s")(who), " looks back over ", _get(w, "p")(who), " shoulder."]), "body": _tmpl([" ", _get(w, "s")(who), " looks at ", _get(w, "p")(who), " own body."])})
    return ((_get(map, key)) or (""))

def genderWord(s=None):
    if (not (s)):
        return "person"
    if _eq(_get(s, "pr"), "she"):
        return "female"
    if _eq(_get(s, "pr"), "he"):
        return "male"
    return "person"

def castRoster(subs=None):
    list = ((subs) or (_arr([])))
    names = _arr([((_get(s, "name")) or (_add(_add(genderWord(s), " "), _add(i, 1)))) for i, s in _enumerate(list)])
    men = _len(_arr([s for s in (list) if _eq(genderWord(s), "male")]))
    women = _len(_arr([s for s in (list) if _eq(genderWord(s), "female")]))
    extra = ""
    if ((men) > (1)):
        extra = _add(extra, " Two different men. Two different faces. Male 2 is not male 1.")
    if ((women) > (1)):
        extra = _add(extra, " Two different females. Two different faces. Female 2 is not female 1.")
    return _add(_add(_add(_add(_add(_add(_add("Cast: ", _join(names, ", ")), ". "), women), " female, "), men), " male."), extra)

def subjectTag(s=None):
    n = _replace(((_get(s, "id")) or ("S1")), "S", "")
    return _tmpl(["<Subject ", n, ">"])

def imageTag(s=None):
    n = _replace(((_get(s, "id")) or ("S1")), "S", "")
    return _tmpl(["<Image ", n, ">"])

def refBindLine(scene=None):
    subs = ((_get(scene, "subs")) or (_arr([])))
    if (not (_len(subs))):
        return ""
    who0 = genderWord(_get(subs, 0))
    def _cb2(s, i):
        who = genderWord(s)
        if _eq(i, 0):
            return _tmpl([subjectTag(s), " is ", imageTag(s), " ", who, " and location."])
        return _tmpl([subjectTag(s), " is ", imageTag(s), " ", who, "."])
    parts = _map(subs, _cb2)
    _push(parts, _tmpl(["The shot starts in ", subjectTag(_get(subs, 0)), "."]))
    _push(parts, _tmpl(["Keep the ", picTag(1), " backdrop. Do not replace the backdrop. Do not add furniture."]))
    _push(parts, _tmpl(["Preserve ", who0, ", place and lighting for all the video."]))
    return _join(parts, " ")

def memeForShot(i=None, t0=None, n=None, cfg=None):
    if (((not (cfg))) or ((not (_get(cfg, "useMeme"))))):
        return ""
    slots = ((_get(cfg, "memes")) or (_arr([])))
    posWord = _obj({"top": "at the top center of the frame", "topleft": "at the top left of the frame", "topright": "at the top right of the frame", "center": "in the center of the frame", "bottom": "at the bottom center of the frame", "bottomleft": "at the bottom left of the frame", "bottomright": "at the bottom right of the frame"})
    dur = _num(((_get(cfg, "dur")) or (10)))
    step = ((dur) if (((n) <= (1))) else (((dur) / (n))))
    t1 = _add(t0, step)
    bits = _arr([])
    for k, m in _enumerate(slots):
        if (((not (m))) or ((not (_get(m, "on"))))):
            continue
        raw = _trim(_str(((_get(m, "text")) or (""))))
        if (not (raw)):
            continue
        txt = _replace(_slice(raw, 0, 80), _R("\"", "g"), "'")
        fill = ((_get(m, "fill")) or ("#ffffff"))
        stroke = ((_get(m, "stroke")) or ("#000000"))
        at = _max(0, _num(((_get(m, "at")) or (0))))
        where = ((_get(posWord, _get(m, "pos"))) or (_get(posWord, "top")))
        if ((((at) >= (((t0) - (0.05))))) and (((at) < (_add(t1, 0.001))))):
            _push(bits, _tmpl([" ON-SCREEN TEXT ", _add(k, 1), " appears at ", ts(at), " ", where, ": \"", txt, "\". Fill ", fill, ". Outline ", stroke, ". Hard caption on the picture. Not an app UI."]))
        else:
            if ((at) < (t0)):
                _push(bits, _tmpl([" ON-SCREEN TEXT ", _add(k, 1), " stays ", where, ": \"", txt, "\". Fill ", fill, ". Outline ", stroke, "."]))
    return _join(bits, "")

def shotAudio(scene=None, shot=None):
    cfg = ((_get(S, "cfg")) or (_obj({})))
    id = ((((_get(shot, "act")) and (_get(_get(shot, "act"), "id")))) or (""))
    st = ((_get(shot, "stage")) or (""))
    d = _lower(((((_get(shot, "cam")) and (_get(_get(shot, "cam"), "d")))) or ("")))
    close = _test(_R("ecu|cu|macro", ""), d)
    mic = (("Close on her mouth.") if (close) else ((("Close on the bodies.") if (_test(_R("mcu", ""), d)) else ("Room around them."))))
    faceOf = _obj({"intro": _get(cfg, "inFace"), "tease": _get(cfg, "teFace"), "hj": _get(cfg, "hjFace"), "bj": _get(cfg, "bjFace"), "breast": _get(cfg, "brFace"), "sex": _get(cfg, "sxFace"), "cum": _get(cfg, "cuFace")})
    face = ((_get(faceOf, st)) or (""))
    mood = ((_get(cfg, "mood")) or (""))
    voice = ((_get(_obj({"cold": "Almost no voice.", "flat": "Almost no voice.", "held": "A sound stays in her throat.", "warm": "A soft moan.", "moan": "She moans.", "loud": "A loud moan.", "gasp": "She gasps.", "cryout": "She cries out.", "scream": "She screams.", "orgasm": "Her voice breaks."}), face)) or (""))
    moodV = ((_get(_obj({"unwilling": "A short refuse sound.", "veryunwilling": "A protest sound.", "shy": "A small sound.", "scared": "A tight scared sound.", "teary": "A wet hitch in her breath.", "giggle": "A short laugh.", "needy": "A needy sound.", "hungry": "A hungry sound."}), mood)) or (""))
    act = ""
    if ((_eq(st, "intro")) or (_eq(id, "introF"))):
        act = "Cloth. Soft breath. No wet sex."
    else:
        if ((_eq(st, "tease")) or (_eq(id, "teaseF"))):
            act = "Fabric. A small exhale. No oral wet."
        else:
            if ((_eq(st, "hj")) or (_eq(id, "hj"))):
                t = _get(cfg, "hjTempo")
                act = (("Fast wet fist on skin. No mouth.") if (_eq(t, "fast")) else ((("Slow wet stroke. Skin on skin. No mouth.") if (_eq(t, "slow")) else ("Wet fist on his cock. No mouth."))))
            else:
                if ((_eq(st, "bj")) or (_eq(id, "bj"))):
                    dep = _get(cfg, "bjDepth")
                    tem = _get(cfg, "bjTempo")
                    wet = _get(cfg, "bjWet")
                    if ((_eq(dep, "deep")) and (((_eq(tem, "fast")) or (_eq(tem, "any"))))):
                        act = "Gag. Wet choke. Whimper through her nose. Spit. No chew. No crunch."
                    else:
                        if _eq(dep, "deep"):
                            act = "Deep wet hold. Gag at the back. Air through her nose. No chew."
                        else:
                            if _eq(dep, "lick"):
                                act = "Quiet tongue on skin. Light wet. No chew."
                            else:
                                if _eq(dep, "lips"):
                                    act = "Soft suck on the head. Small wet clicks. No chew."
                                else:
                                    if _eq(tem, "fast"):
                                        act = "Fast wet bob. Spit. A muffled sound. No chew. No crunch."
                                    else:
                                        if _eq(wet, "sloppy"):
                                            act = "Sloppy spit strings. Wet lips. No chew."
                                        else:
                                            act = "Wet lips on skin. Soft suction. Air through her nose. No chew. No crunch."
                else:
                    if ((((_eq(st, "breast")) or (_eq(id, "titfuck")))) or (_eq(id, "breastplay"))):
                        act = "Skin on skin. Soft breast slide. Breath."
                    else:
                        if ((((_eq(st, "sex")) or (_eq(id, "piv")))) or (_eq(id, "anal"))):
                            b = _get(cfg, "sxBounce")
                            hole = (("Wet of her ass, not a mouth.") if (((_eq(id, "anal")) or (_eq(_get(cfg, "sxKind"), "anal")))) else ("Wet of her pussy, not a mouth."))
                            if ((((_eq(b, "hard")) or (_eq(b, "fast")))) or (_eq(b, "absurd"))):
                                act = _add(_add("Hard hip slap. ", hole), " A moan on the thrust.")
                            else:
                                if ((_eq(b, "slow")) or (_eq(b, "none"))):
                                    act = _add(_add("Slow wet in-out. ", hole), " Breath.")
                                else:
                                    act = _add(_add("Hip slap. ", hole), " Two breaths.")
                        else:
                            if ((_eq(st, "cum")) or (_eq(id, "cumF"))):
                                w = ((_get(cfg, "cumWhere")) or (""))
                                if _test(_R("mouth|swallow|tongue|lips", ""), w):
                                    act = "Wet pulses in her mouth. Swallow. No chew."
                                else:
                                    if _eq(w, "inside"):
                                        act = "Held breath. Wet pulses inside her."
                                    else:
                                        act = "Wet pulses. Drip on skin. A breath."
                            else:
                                act = "Breath. Skin."
    bits = _arr([_x for _x in (_arr(["AUDIO:", mic, act, voice, moodV])) if _x])
    return _add(" ", _join(bits, " "))

def ageLockLine(cfg=None):
    if (not (cfg)):
        return ""
    bits = _arr([])
    if ((((((_neq(_get(cfg, "useFem"), False)) and (_get(cfg, "fAge")))) and (_neq(_get(cfg, "fAge"), "asref")))) and (_neq(_get(cfg, "fAge"), "any"))):
        f = _obj({"18": "female 1 is 18, young adult female, adult body", "20": "female 1 is early 20s adult", "25": "female 1 is mid 20s adult", "30": "female 1 is in her 30s, adult", "40": "female 1 is in her 40s, mature adult", "50": "female 1 is in her 50s, older adult", "60": "female 1 is in her 60s, senior adult", "70": "female 1 is in her 70s, old adult", "80": "female 1 is in her 80s, elderly adult", "90": "female 1 is 90, granny, very old adult"})
        if _get(f, _get(cfg, "fAge")):
            _push(bits, _get(f, _get(cfg, "fAge")))
    if ((((((_neq(_get(cfg, "useMan"), False)) and (_get(cfg, "manAge")))) and (_neq(_get(cfg, "manAge"), "asref")))) and (_neq(_get(cfg, "manAge"), "any"))):
        m = _obj({"18": "male 1 is 18, young adult man, adult body", "20": "male 1 is early 20s adult", "25": "male 1 is mid 20s adult", "30": "male 1 is in his 30s, adult", "40": "male 1 is in his 40s, mature adult", "50": "male 1 is in his 50s, older adult", "60": "male 1 is in his 60s, senior adult", "70": "male 1 is in his 70s, old adult", "80": "male 1 is in his 80s, elderly adult", "90": "male 1 is 90, grandpa, very old adult"})
        if _get(m, _get(cfg, "manAge")):
            _push(bits, _get(m, _get(cfg, "manAge")))
    return ((_add(_add("AGE: ", _join(bits, ". ")), ". ")) if (_len(bits)) else (""))

def expLineForShot(shot=None, cfg=None):
    if (((not (cfg))) or ((not (shot)))):
        return ""
    st = ((_get(shot, "stage")) or (""))
    key = _get(_obj({"hj": _get(cfg, "hjExp"), "bj": _get(cfg, "bjExp"), "breast": _get(cfg, "brExp"), "sex": _get(cfg, "sxExp")}), st)
    if (((((not (key))) or (_eq(key, "off")))) or (_eq(key, "any"))):
        return ""
    hj = _obj({"first": "EXPERIENCE first time. Her hands do not know the grip yet. She misses the stroke, stops, starts again. Uneven. She watches her own fist like she is learning.", "new": "EXPERIENCE inexperienced. Her stroke is clumsy. The rhythm breaks. She corrects the grip mid-move. Trying, not clean.", "exp": "EXPERIENCE experienced. Her fist knows the shaft. Even stroke. She adjusts pressure without thinking.", "master": "EXPERIENCE master. Her hands run him. Tight, exact, no wasted motion. She sets the pace."})
    bj = _obj({"first": "EXPERIENCE first time. Her mouth is unsure. She takes too little, then too much. She pulls off to breathe. Teeth almost catch. She learns the angle as she goes.", "new": "EXPERIENCE inexperienced. The bob is uneven. She loses the seal and finds it again. She uses her hand more than her mouth when she gets lost.", "exp": "EXPERIENCE experienced. Her mouth stays sealed. She knows the depth. Even bob. She breathes through her nose and stays on him.", "master": "EXPERIENCE master. Her mouth works him on purpose. She controls depth and tempo. No panic. No wasted motion."})
    br = _obj({"first": "EXPERIENCE first time. She does not know how to hold her breasts yet. The shaft slips out. She pushes them back together and starts again.", "new": "EXPERIENCE inexperienced. The slide is clumsy. She squeezes too hard, then too light. She keeps the act but the rhythm is messy.", "exp": "EXPERIENCE experienced. She keeps her breasts around him. Even slide. She knows when to press.", "master": "EXPERIENCE master. She works her chest like a grip. Exact pressure. The shaft stays in the cleavage."})
    sx = _obj({"first": "EXPERIENCE first time. Her hips do not know the timing. She tenses, then moves late. Short unsure rolls. She follows him more than she leads.", "new": "EXPERIENCE inexperienced. Her bounce is uneven. She loses the angle and finds it. Trying to match him.", "exp": "EXPERIENCE experienced. Her hips meet him on time. She knows how to take the stroke. Clean motion.", "master": "EXPERIENCE master. She rides or takes him on purpose. She sets the grind. No wasted hip."})
    pack = _get(_obj({"hj": hj, "bj": bj, "breast": br, "sex": sx}), st)
    return ((_add(_get(pack, key), " ")) if (((pack) and (_get(pack, key)))) else (""))

def takeBridge(prev=None, next=None):
    k = _add(_add(((prev) or ("")), ">"), ((next) or ("")))
    map = _obj({"intro>tease": "From that same stance she starts to tease. She stays in the Picture 1 crop.", "intro>hj": "From that same stance she reaches to him. She lowers in view.", "intro>bj": "From that same stance she goes down to his cock in view.", "intro>breast": "From that same stance she brings her chest to him in view.", "intro>sex": "From that same stance she takes him in view.", "intro>cum": "From that same stance he finishes on her in view.", "tease>hj": "From the tease her hand finds him. She does not leave the frame.", "tease>bj": "From the tease she lowers her mouth to him in view.", "tease>breast": "From the tease she presses her chest to him in view.", "tease>sex": "From the tease she takes him in view.", "tease>cum": "From the tease he finishes on her in view.", "hj>bj": "Her fist is still on him. She brings her mouth to the same cock in view.", "hj>breast": "Her hand leaves the stroke and she brings her chest to him in view.", "hj>sex": "Her hand leaves the stroke and she takes him in view.", "hj>cum": "Her fist is still on him when he finishes in view.", "bj>breast": "Her mouth leaves him and she brings her chest to the same cock in view.", "bj>sex": "Her mouth leaves him and she takes the same cock in view.", "bj>cum": "Her mouth is still on him when he finishes in view.", "breast>sex": "Her chest leaves the shaft and she takes him in view.", "breast>cum": "Her chest is still on him when he finishes in view.", "sex>cum": "He stays in that same fuck and finishes in view.", "bj>hj": "Her mouth slides off and her hand stays on the same cock in view.", "sex>bj": "He pulls back in view and her mouth takes the same cock."})
    return ((_get(map, k)) or (""))

def manJoinLine(shot=None, cfg=None):
    st = ((shot) and (_get(shot, "stage")))
    box = _get(_obj({"intro": "inManJoin", "tease": "teManJoin", "hj": "hjManJoin", "bj": "bjManJoin", "breast": "brManJoin", "sex": "sxManJoin", "cum": "cuManJoin"}), st)
    if (((not (box))) or ((not (gc(box))))):
        return ""
    return "The male walks into this same <Picture 1> frame from the edge. His feet take steps. He arrives in her scene. The camera does not cut. Do not spawn him. Do not switch to his picture. "

def forceRefLine(cfg=None):
    if (((not (cfg))) or ((not (_get(cfg, "lockLight"))))):
        return ""
    return "LIGHT LOCK this shot. Same lighting as <Picture 1> on <Subject 1>. Same light direction. Same color grade. Same shadow side. Same brightness on her skin as the start frame. Ignore lighting from any other picture. Do not relight. Do not add a new key light. "

def firstFrameLine(cfg=None):
    raw = _trim(_str(((((cfg) and (_get(cfg, "firstFrame")))) or (""))))
    if (not (raw)):
        return ""
    return _add(_add("FIRST FRAME: ", _trim(_replace(_replace(raw, _R("[\"\\n]+", "g"), " "), _R("\\s+", "g"), " "))), " That is the Picture 1 still. The clip starts on this. ")

def shotText(scene=None, shot=None, i=None, n=None, t0=None, opt=None):
    opt = ((opt) or (_obj({})))
    action = actLine(scene, shot)
    noCam = (not ((not (((_get(S, "cfg")) and (_eq(_get(_get(S, "cfg"), "useCam"), False)))))))
    cam = (("") if (((_get(opt, "skipCam")) or (noCam))) else (cameraLine(shot)))
    aud = shotAudio(scene, shot)
    meme = memeForShot(i, t0, n, _get(S, "cfg"))
    s1 = ((subjectTag(_get(_get(scene, "subs"), 0))) if (((_get(scene, "subs")) and (_get(_get(scene, "subs"), 0)))) else ("<Subject 1>"))
    hasFF = (not ((not (((_get(S, "cfg")) and (_trim(_str(((_get(_get(S, "cfg"), "firstFrame")) or (""))))))))))
    lock = ""
    if ((((_get(S, "coherence")) and (_eq(i, 0)))) and ((not (hasFF)))):
        who = ((genderWord(_get(_get(scene, "subs"), 0))) if (((_get(scene, "subs")) and (_get(_get(scene, "subs"), 0)))) else ("female"))
        lock = _tmpl(["exactly same ", s1, " frame. Same backdrop as ", picTag(1), ". Same ", who, " pose. "])
    pov = (("POV VIEW, CAMERA MAN POV. ") if ((((((not (noCam))) and (_get(shot, "cam")))) and (((_get(_get(shot, "cam"), "pov")) or (_test(_R("point of view|first person", "i"), ((_get(_get(shot, "cam"), "ang")) or ("")))))))) else (""))
    cine = (not ((not ((((((not (noCam))) and (_get(shot, "cam")))) and (_get(_get(shot, "cam"), "join")))))))
    flow = ((_get(S, "cfg")) and (_neq(_get(_get(S, "cfg"), "cutMode"), "cuts")))
    stg = ((_get(shot, "stage")) or (""))
    softAct = ((_eq(stg, "intro")) or (_eq(stg, "tease")))
    open = ((_tmpl([s1, " and <Subject 4>. "])) if (hasFF) else (_tmpl([s1, " and <Subject 4>, exactly same ", s1, " frame. "])))
    join = ((_add(takeBridge(_get(opt, "prevStage"), _get(shot, "stage")), " ")) if (((((i) > (0))) and (flow))) else (((((_get(_get(shot, "cam"), "join")) or (""))) if (((((cine) and ((not (softAct))))) and (((i) > (0))))) else ((("Jump cut. ") if (((((i) > (0))) and ((not (flow))))) else (""))))))
    exp = expLineForShot(shot, _get(S, "cfg"))
    ages = ((ageLockLine(_get(S, "cfg"))) if (((_eq(i, 0)) or (_get(opt, "full")))) else (""))
    look = (("Maintain the ending appearance of shot 1. Same clothes state. Same hair. Same skin shine. Do not redress. Do not retie or untie hair unless this shot writes it. Do not reset to the first frame look. ") if (((((_get(S, "cfg")) and (_get(_get(S, "cfg"), "contEnter")))) and (((i) > (0))))) else (""))
    stamp = ((_add(_replace(_replace(_trim(_str(_get(_get(S, "cfg"), "shotFixText"))), _R("[\"\\n]+", "g"), " "), _R("\\s+", "g"), " "), " ")) if ((((((((not (hasFF))) and (_get(S, "cfg")))) and (_get(_get(S, "cfg"), "useShotFix")))) and (_trim(_str(((_get(_get(S, "cfg"), "shotFixText")) or (""))))))) else (""))
    hideM = (("MALE 1 FACE OUT OF FRAME. Frame him from the neck down. His head is cropped off the top. Camera stays on his torso, hips and cock. Do not tilt up to his eyes. ") if (((_get(S, "cfg")) and (_get(_get(S, "cfg"), "hideManFace")))) else (""))
    clad = (("CLOTHED. Picture 1 garments stay on. Breast and ass lines are shape under fabric. Do not strip her. Do not invent bare breasts or a bare ass unless this shot writes the clothes moved. ") if (((((_get(S, "cfg")) and (_neq(_get(_get(S, "cfg"), "useFem"), False)))) and (_neq(_get(_get(S, "cfg"), "fClothed"), False)))) else (""))
    light = forceRefLine(_get(S, "cfg"))
    body = _trim(_replace(_tmpl([open, light, manJoinLine(shot, _get(S, "cfg")), stamp, hideM, clad, pov, join, lock, look, ages, exp, action, aud, meme, " ", cam]), _R("\\s+", "g"), " "))
    if _get(opt, "inner"):
        return _tmpl(["Then ", body])
    return _tmpl(["[Shot ", _add(i, 1), "] At ", ts(t0), ", ", body])

def picTag(n=None):
    return _tmpl(["<Picture ", n, ">"])

def _hdrCockSize(cfgH=None):
    len = _obj({"tiny": "very tiny", "short": "short", "average": "average length", "long": "long", "verylong": "very long"})
    girth = _obj({"thin": "very thin", "slim": "slim", "average": "average girth", "thick": "thick", "enormous": "enormous girth"})
    a = _get(len, _get(cfgH, "manLen"))
    b = _get(girth, _get(cfgH, "manGirth"))
    if ((a) and (b)):
        return _add(_add(_add(a, " "), b), " hard cock")
    if a:
        return _add(a, " hard cock")
    if b:
        return _add(b, " hard cock")
    return "hard veiny cock"

def headerText(scene=None):
    subs = ((_get(scene, "subs")) or (_arr([])))
    s1 = _get(subs, 0)
    lines = _arr([])
    _push(lines, _tmpl(["For the target video, at 00:00.000 into the target video, ", picTag(1), " (from [Shot 1]) is fully referenced."]))
    _push(lines, _tmpl(["Shot 1 begins exactly from the composition of ", picTag(1), ". Same face, clothes, pose, crop and backdrop. Do not open on a different place."]))
    fr = forceRefLine(_get(S, "cfg"))
    if fr:
        _push(lines, fr)
    ff = firstFrameLine(_get(S, "cfg"))
    if ff:
        _push(lines, ff)
    _push(lines, "subject_definitions:")
    cfgH = ((_get(S, "cfg")) or (_obj({})))
    manBits = _arr([])
    if _neq(_get(cfgH, "useMan"), False):
        look = _obj({"asref": "same face as the picture", "normal": "ordinary male face, not ugly, not model-handsome", "ugly": "ugly male face, uneven, heavy features, not handsome", "handsome": "handsome male face, clear jaw, good features", "rough": "rough male face, lined, hard mouth, short stubble"})
        body = _obj({"asref": "same body as the picture", "skinny": "skinny male body, thin frame, little fat, narrow waist, lean arms and legs, hip bones and ribs readable, light weight", "average": "average male body, not skinny, not fat, normal belly, normal weight", "fat": "fat male body, soft thick belly that hangs a little, heavy chest, thick arms and thighs, real extra weight when he leans on her", "obese": "obese male body, very large and very fat, huge hanging belly, thick rolls at the waist and back, wide heavy hips and thighs, dense weight that pins and presses, breath heavy", "muscular": "muscular male body, thick chest and arms, visible muscle, tight hard stomach, heavy in a hard way not a soft belly", "stocky": "stocky male body, short thick torso, wide shoulders, heavy limbs, dense compact weight, not tall, not skinny"})
        mm = _obj({"calm": "calm man", "hungry": "hungry man", "rough": "rough heavy-handed man", "gentle": "gentle man", "smug": "smug man", "focused": "focused man", "eager": "eager man"})
        len = _obj({"tiny": "very tiny short cock", "short": "short cock", "average": "average length cock", "long": "long cock", "verylong": "very long cock"})
        girth = _obj({"thin": "very thin cock", "slim": "slim cock", "average": "average girth cock", "thick": "thick girthy cock", "enormous": "enormous girth cock"})
        ageM = _obj({"18": "18 year old adult man. Young adult face. Smooth skin. Adult body, not a boy.", "20": "early 20s adult man. Young adult face. Fresh skin. Adult frame.", "25": "mid 20s adult man. Settled young adult face. Adult body.", "30": "30s adult man. Adult face. Light lines at the eyes. Adult body, full grown.", "40": "40s adult man. Mature face. Clear age lines. Adult body. Not young.", "50": "50s adult man. Older adult face. Deeper lines. Adult body with age on it.", "60": "60s adult man. Senior adult face. Grey in the hair if it shows. Lined skin. Older adult body.", "70": "70s older adult man. Aged face. Thin skin. Visible age. Old adult body.", "80": "80s old adult man. Elderly face. Deep wrinkles. Thin old skin. Old adult body.", "90": "90 year old grandpa. Very old adult man. Heavy wrinkles. Loose old skin. Frail old adult body. Not young."})
        skinM = _obj({"pale": "pale white skin", "fair": "fair skin", "light": "light skin", "olive": "olive skin", "tan": "tan skin", "brown": "brown skin", "dark": "dark skin", "deep": "deep dark skin"})
        if ((_get(look, _get(cfgH, "manLook"))) and ((not (_get(cfgH, "hideManFace"))))):
            _push(manBits, _get(look, _get(cfgH, "manLook")))
        if _get(body, _get(cfgH, "manBody")):
            _push(manBits, _get(body, _get(cfgH, "manBody")))
        if _get(mm, _get(cfgH, "manMood")):
            _push(manBits, _get(mm, _get(cfgH, "manMood")))
        if _get(ageM, _get(cfgH, "manAge")):
            _push(manBits, _get(ageM, _get(cfgH, "manAge")))
        if _get(skinM, _get(cfgH, "manSkin")):
            _push(manBits, _get(skinM, _get(cfgH, "manSkin")))
        if _get(len, _get(cfgH, "manLen")):
            _push(manBits, _get(len, _get(cfgH, "manLen")))
        if _get(girth, _get(cfgH, "manGirth")):
            _push(manBits, _get(girth, _get(cfgH, "manGirth")))
    manExtra = ((_add(", ", _join(manBits, ", "))) if (_len(manBits)) else (""))
    cockSize = _hdrCockSize(cfgH)
    femBits = _arr([])
    if _neq(_get(cfgH, "useFem"), False):
        breasts = ((_obj({"flat": "very small flat chest as shape under her clothes, fabric stays on", "small": "small breasts as shape under her clothes, fabric stays on, not bare", "medium": "medium breasts as shape under her clothes, fabric stays on, not bare", "large": "large heavy breasts as shape under her clothes, fabric stays on, not bare", "huge": "huge heavy breasts as shape under her clothes, fabric stays on, not bare"})) if (_neq(_get(cfgH, "fClothed"), False)) else (_obj({"flat": "very small flat chest, almost no breast, no bounce", "small": "small light breasts, little bounce", "medium": "medium breasts, clear shape, moderate bounce", "large": "large heavy breasts, visible weight, they bounce and flatten", "huge": "huge heavy breasts, a lot of mass, they swing, spill and press"})))
        ass = ((_obj({"flat": "flat ass as shape under her clothes, fabric stays on", "small": "small ass as shape under her clothes, fabric stays on", "round": "round ass as shape under her clothes, fabric stays on", "big": "big ass as shape under her clothes, fabric stays on, not bare", "huge": "huge ass as shape under her clothes, fabric stays on, not bare"})) if (_neq(_get(cfgH, "fClothed"), False)) else (_obj({"flat": "flat ass, little meat", "small": "small ass", "round": "round ass, clear shape", "big": "big ass, heavy, it slaps and spreads", "huge": "huge heavy ass, a lot of mass, it shakes and flattens"})))
        height = _obj({"tiny": "very short height, small against him", "short": "short height", "average": "average height", "tall": "tall height, long limbs", "giant": "giant height, she towers"})
        frame = _obj({"petite": "very petite frame, small bones, thin limbs, little weight", "slim": "slim frame, narrow waist, little fat, light body", "average": "average female frame, normal waist and thighs", "thick": "thick frame, wide hips, heavy thighs, soft waist, meat on the motion", "fat": "fat frame, soft belly, thick arms and thighs, flesh jiggles, extra weight", "obese": "obese heavy frame, very large, thick rolls, big belly, heavy arms and thighs, real mass that moves slow"})
        ageF = _obj({"18": "18 year old adult female. Young adult face. Smooth skin. Adult body, not a child.", "20": "early 20s adult female. Young adult face. Fresh skin. Adult frame.", "25": "mid 20s adult female. Settled young adult face. Adult body.", "30": "30s adult female. Adult face. Light lines at the eyes. Adult body, full grown.", "40": "40s adult female. Mature face. Clear age lines. Adult body. Not young.", "50": "50s adult female. Older adult face. Deeper lines. Adult body with age on it.", "60": "60s adult female. Senior adult face. Age in the hair if it shows. Lined skin. Older adult body.", "70": "70s older adult female. Aged face. Thin skin. Visible age. Old adult body.", "80": "80s old adult female. Elderly face. Deep wrinkles. Thin old skin. Old adult body.", "90": "90 year old granny. Very old adult female. Heavy wrinkles. Loose old skin. Frail old adult body. Not young."})
        if _get(ageF, _get(cfgH, "fAge")):
            _push(femBits, _get(ageF, _get(cfgH, "fAge")))
        if _get(breasts, _get(cfgH, "fBreast")):
            _push(femBits, _get(breasts, _get(cfgH, "fBreast")))
        if _get(height, _get(cfgH, "fHeight")):
            _push(femBits, _get(height, _get(cfgH, "fHeight")))
        if _get(frame, _get(cfgH, "fFrame")):
            _push(femBits, _get(frame, _get(cfgH, "fFrame")))
        if _get(ass, _get(cfgH, "fAss")):
            _push(femBits, _get(ass, _get(cfgH, "fAss")))
        if _neq(_get(cfgH, "fClothed"), False):
            _push(femBits, "clothes from the picture stay on. Body size is shape under fabric. Not already nude")
    femExtra = ((_add(", ", _join(femBits, ", "))) if (_len(femBits)) else (""))
    for i, s in _enumerate(subs):
        who = genderWord(s)
        pn = _add(i, 1)
        maleCount = _len(_arr([s for s in (subs) if _eq(genderWord(s), "male")]))
        maleMark = (("1man") if (((maleCount) <= (1))) else (_add(_add(_add(_add(maleCount, "men, this is male "), _len(_arr([x for j, x in _enumerate(subs) if ((((j) <= (i))) and (_eq(genderWord(x), "male")))]))), " of "), maleCount)))
        hideBit = ((" Face out of frame. Head cropped off the top. Neck down only.") if (_get(cfgH, "hideManFace")) else (""))
        maleLine = _tmpl([subjectTag(s), " is ", picTag(pn), " penis out, ", maleMark, ", male focus, nude, penis, pubic hair, uncensored, erection, male pubic hair, bara, veins, realistic, veiny penis, leg hair, arm hair, hairy, body hair, ", cockSize, manExtra, ". Same man as ", picTag(pn), ". Not the other male.", hideBit])
        if _eq(who, "male"):
            if _eq(i, 0):
                _push(lines, _add(maleLine, _tmpl([" ", picTag(pn), " = this person. Keep the ", picTag(pn), " backdrop."])))
            else:
                _push(lines, maleLine)
        else:
            if _eq(i, 0):
                _push(lines, _tmpl([subjectTag(s), " is one ", who, " from ", picTag(pn), ". Same ", who, ". ", picTag(pn), " = this person. Keep the ", picTag(pn), " backdrop", femExtra, "."]))
            else:
                _push(lines, _tmpl([subjectTag(s), " is one ", who, " from ", picTag(pn), ". Same ", who, femExtra, "."]))
    _push(lines, _tmpl(["<Subject 4> is ", picTag(1), " backdrop and light. Not a new backdrop."]))
    dur = ((_get(_get(S, "cfg"), "dur")) if (((_get(S, "cfg")) and (_get(_get(S, "cfg"), "dur")))) else ("10"))
    titles = _arr([_x for _x in (_arr([((((((_get(sh, "act")) and (_get(_get(sh, "act"), "title")))) or (_get(sh, "stage")))) or (((_get(scene, "act")) and (_get(_get(scene, "act"), "title"))))) for sh in (((_get(S, "shots")) or (_arr([]))))])) if _x])
    actBit = ((_join(titles, " then ")) if (_len(titles)) else (((_get(_get(scene, "act"), "title")) if (_get(scene, "act")) else ("the scene"))))
    _push(lines, "summary:")
    _push(lines, _tmpl(["[reference generation] ", dur, "s from ", picTag(1), ". ", actBit, ". ", castRoster(subs), ". Same backdrop.", ((" One locked take. Camera holds. The act develops in view. Do not start a new shot.") if (_neq(_get(cfgH, "cutMode"), "cuts")) else (" Jump cuts allowed."))]))
    _push(lines, "retention_analysis:")
    if s1:
        _push(lines, _tmpl([subjectTag(s1), ": fully_preserved - one ", genderWord(s1), ". ", picTag(1), "."]))
    for i, s in _enumerate(_slice(subs, 1)):
        _push(lines, _tmpl([subjectTag(s), ": fully_preserved - one ", genderWord(s), ". ", picTag(_add(i, 2)), "."]))
    _push(lines, _tmpl(["<Subject 4> backdrop: fully_preserved on every shot. Do not replace the backdrop. <Subject 4> is ", picTag(1), " backdrop and light."]))
    if _get(cfgH, "lockLight"):
        _push(lines, _tmpl([picTag(1), " lighting: fully_preserved on every shot. Same light direction, color grade and shadow side as the ", ((subjectTag(s1)) if (s1) else ("<Subject 1>")), " start frame. Ignore lighting from any other picture."]))
    _push(lines, "detailed_description:")
    _push(lines, _tmpl(["Begin exactly from ", picTag(1), ". ", ((subjectTag(s1)) if (s1) else ("<Subject 1>")), " stays the female in that frame. Same face. Same clothes. Same pose. Same crop. Same backdrop and light. Do not cut to another place. Do not replace her with a new female. The first motion starts from this pose."]))
    _push(lines, _add(castRoster(subs), ". Keep every named person. Do not drop a second male or a second female."))
    cfg = ((_get(S, "cfg")) or (_obj({})))
    if ((_get(cfg, "sceneFormat")) and (_neq(_get(cfg, "sceneFormat"), "off"))):
        _push(lines, ((((_get(FORMAT, _get(cfg, "sceneFormat"))) and (_get(_get(FORMAT, _get(cfg, "sceneFormat")), "spine")))) or (_add(_add("FORMAT ", _get(cfg, "sceneFormat")), ". Same Picture 1 backdrop."))))
    if ((((_neq(_get(cfg, "useCloth"), False)) and (_get(scene, "clothesKey")))) and (_neq(_get(scene, "clothesKey"), "asref"))):
        _push(lines, _get(CLOTHES, _get(scene, "clothesKey")))
    if ((((((_neq(_get(cfg, "useCloth"), False)) and (_get(scene, "clothMess")))) and (_neq(_get(scene, "clothMess"), "asref")))) and (_get(CLOTH_MESS, _get(scene, "clothMess")))):
        _push(lines, _get(CLOTH_MESS, _get(scene, "clothMess")))
    if ((((_neq(_get(cfg, "usePlace"), False)) and (_get(scene, "placeKey")))) and (_neq(_get(scene, "placeKey"), "asref"))):
        _push(lines, _get(PLACE, _get(scene, "placeKey")))
    if ((((((_neq(_get(cfg, "usePlace"), False)) and (_get(scene, "placeLight")))) and (_neq(_get(scene, "placeLight"), "asref")))) and (_get(PLACE_LIGHT, _get(scene, "placeLight")))):
        _push(lines, _get(PLACE_LIGHT, _get(scene, "placeLight")))
    if ((_get(cfg, "useInBypass")) and (_trim(_str(((_get(cfg, "inBypassText")) or ("")))))):
        _push(lines, "INTRO POSE BYPASS on.")
    else:
        if _get(cfg, "useIntro"):
            _push(lines, _add(_add(_add(_add(_add(_add("INTRO SELECT: ", _get(cfg, "introDo")), ", she looks "), _get(cfg, "inLook")), ", face "), _get(cfg, "inFace")), "."))
    if ((_get(cfg, "useTeBypass")) and (_trim(_str(((_get(cfg, "teBypassText")) or ("")))))):
        _push(lines, "TEASE POSE BYPASS on.")
    else:
        if _get(cfg, "useTease"):
            _push(lines, _add(_add(_add(_add(_add(_add("TEASE SELECT: ", _get(cfg, "teaseDo")), ", she looks "), _get(cfg, "teLook")), ", face "), _get(cfg, "teFace")), "."))
    if ((_get(cfg, "useHjBypass")) and (_trim(_str(((_get(cfg, "hjBypassText")) or ("")))))):
        _push(lines, "HJ POSE BYPASS on.")
    else:
        if _get(cfg, "useHj"):
            _push(lines, _add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add("HJ SELECT: position ", _get(cfg, "hjPos")), ", grip "), _get(cfg, "hjGrip")), ", tempo "), _get(cfg, "hjTempo")), ", look "), _get(cfg, "hjLook")), ", face "), _get(cfg, "hjFace")), ", exp "), _get(cfg, "hjExp")), "."))
    if ((_get(cfg, "useBjBypass")) and (_trim(_str(((_get(cfg, "bjBypassText")) or ("")))))):
        _push(lines, "BJ POSE BYPASS on.")
    else:
        if _get(cfg, "useBj"):
            _push(lines, _add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add("BJ SELECT: position ", _get(cfg, "bjPos")), ", depth "), _get(cfg, "bjDepth")), ", look "), _get(cfg, "bjLook")), ", wet "), _get(cfg, "bjWet")), ", tempo "), _get(cfg, "bjTempo")), ", hands "), _get(cfg, "bjHands")), ", face "), _get(cfg, "bjFace")), ", exp "), _get(cfg, "bjExp")), "."))
    if ((_get(cfg, "useBrBypass")) and (_trim(_str(((_get(cfg, "brBypassText")) or ("")))))):
        _push(lines, "BREAST POSE BYPASS on.")
    else:
        if _get(cfg, "useBreast"):
            _push(lines, _add(_add(_add(_add(_add(_add(_add(_add("BREAST SELECT: ", _get(cfg, "brKind")), ", she looks "), _get(cfg, "brLook")), ", face "), _get(cfg, "brFace")), ", exp "), _get(cfg, "brExp")), "."))
    if ((_get(cfg, "useSxBypass")) and (_trim(_str(((_get(cfg, "sxBypassText")) or ("")))))):
        _push(lines, "SEX POSE BYPASS on.")
    else:
        if _get(cfg, "useSex"):
            _push(lines, _add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add("SEX SELECT: ", _get(cfg, "sxKind")), " in "), _get(cfg, "sxPos")), ", bounce "), _get(cfg, "sxBounce")), ", she looks "), _get(cfg, "sxLook")), ", face "), _get(cfg, "sxFace")), ", exp "), _get(cfg, "sxExp")), "."))
    if ((_get(cfg, "useCuBypass")) and (_trim(_str(((_get(cfg, "cuBypassText")) or ("")))))):
        _push(lines, "CUM POSE BYPASS on.")
    else:
        if _get(cfg, "useCum"):
            _push(lines, _add(_add(_add(_add(_add(_add(_add(_add(_add(_add("CUM SELECT: ", _get(cfg, "cumWhere")), ", quantity "), _get(cfg, "cuQty")), ", finish "), ((_get(cfg, "cuFinish")) or ("pulse"))), ", she looks "), _get(cfg, "cuLook")), ", face "), _get(cfg, "cuFace")), "."))
    if _neq(_get(cfg, "useFem"), False):
        bW = _obj({"asref": "like the picture", "flat": "very small flat", "small": "small", "medium": "medium", "large": "large", "huge": "huge"})
        hW = _obj({"asref": "like the picture", "tiny": "very small", "short": "short", "average": "average", "tall": "tall", "giant": "giant"})
        frW = _obj({"asref": "like the picture", "petite": "very petite", "slim": "slim", "average": "average", "thick": "thick", "fat": "fat", "obese": "obese heavy"})
        aW = _obj({"asref": "like the picture", "flat": "flat", "small": "small", "round": "round", "big": "big", "huge": "huge"})
        _push(lines, _add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add("FEMALE SELECT: mood ", _get(cfg, "mood")), ", age "), ((_get(cfg, "fAge")) or ("ref"))), ", breasts "), ((_get(bW, _get(cfg, "fBreast"))) or (_get(cfg, "fBreast")))), ", height "), ((_get(hW, _get(cfg, "fHeight"))) or (_get(cfg, "fHeight")))), ", frame "), ((_get(frW, _get(cfg, "fFrame"))) or (_get(cfg, "fFrame")))), ", ass "), ((_get(aW, _get(cfg, "fAss"))) or (_get(cfg, "fAss")))), ((", clothed under fabric") if (_neq(_get(cfg, "fClothed"), False)) else (""))), "."))
    if _neq(_get(cfg, "useMan"), False):
        lookW = _obj({"asref": "like the picture", "normal": "normal face", "ugly": "ugly face", "handsome": "handsome face", "rough": "rough face"})
        bodyW = _obj({"asref": "like the picture", "skinny": "skinny thin frame", "average": "average build", "fat": "fat soft belly", "obese": "obese heavy hanging belly", "muscular": "muscular defined", "stocky": "stocky thick torso"})
        moodW = _obj({"calm": "calm", "hungry": "hungry", "rough": "rough", "gentle": "gentle", "smug": "smug", "focused": "focused", "eager": "eager"})
        _push(lines, _add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add(_add("MAN SELECT: look ", ((_get(lookW, _get(cfg, "manLook"))) or (_get(cfg, "manLook")))), ", body "), ((_get(bodyW, _get(cfg, "manBody"))) or (_get(cfg, "manBody")))), ", mood "), ((_get(moodW, _get(cfg, "manMood"))) or (_get(cfg, "manMood")))), ", age "), ((_get(cfg, "manAge")) or ("ref"))), ", skin "), ((_get(cfg, "manSkin")) or ("ref"))), ", clothes "), ((_get(cfg, "manCloth")) or ("ref"))), ", length "), ((_get(cfg, "manLen")) or ("ref"))), ", girth "), ((_get(cfg, "manGirth")) or ("ref"))), "."))
    if ((((((_neq(_get(cfg, "useMan"), False)) and (_get(cfg, "manCloth")))) and (_neq(_get(cfg, "manCloth"), "asref")))) and (_get(MAN_CLOTHES, _get(cfg, "manCloth")))):
        _push(lines, _get(MAN_CLOTHES, _get(cfg, "manCloth")))
    if ((_get(cfg, "relate")) and (_neq(_get(cfg, "relate"), "off"))):
        _push(lines, _add(_add("RELATE: ", _get(cfg, "relate")), "."))
    if _get(cfg, "contEnter"):
        _push(lines, "CONTINUITY: after shot 1, keep the ending look of shot 1. Clothes and hair stay as they ended. Do not reset appearance.")
    return _join(lines, "\n")

def artifactLine(cfg=None):
    if (((not (cfg))) or (_eq(_get(cfg, "artifactFix"), "off"))):
        return ""
    light = "ARTIFACT LOCK: Each person keeps two arms, two legs, one head. Hands stay attached to the same wrists. When a hand is readable: five separate fingers, a firm grip or a flat palm, knuckles bend. Weight on planted feet. Joints stay in normal range. Bodies do not melt into each other or into the furniture."
    if _eq(_get(cfg, "artifactFix"), "light"):
        return light
    return _add(light, " Faces stay the same count of eyes, one nose, one mouth. No extra limb growing mid-shot. No face smear. No motion-blur smear that turns a hand into a paddle. Skin stays skin, not wax. Hair stays hair, not a smear. If a hand reaches at the lens, keep it just off the near corners rather than a giant foreshortened claw.")

def footerText():
    lines = _arr([])
    art = artifactLine(_get(S, "cfg"))
    if art:
        _push(lines, art)
    if _neq(_get(_get(S, "scene"), "placeKey"), "asref"):
        _push(lines, _tmpl(["Use the written place only if it matches ", picTag(1), ". Do not add a second backdrop. No crowd."]))
    if ((((_get(S, "cfg")) and (_get(_get(S, "cfg"), "audio")))) and (_neq(_get(_get(S, "cfg"), "useTime"), False))):
        stages = _arr([])
        for sh in ((_get(S, "shots")) or (_arr([]))):
            if ((_get(sh, "stage")) and ((not (_includes(stages, _get(sh, "stage")))))):
                _push(stages, _get(sh, "stage"))
        bed = _join(_arr([_x for _x in (_arr([_get(AUDIO_STAGE, st) for st in (stages)])) if _x]), " ")
        pack = ((_get(STYLE, _get(_get(S, "cfg"), "stylePack"))) if (((((_get(_get(S, "cfg"), "stylePack")) and (_neq(_get(_get(S, "cfg"), "stylePack"), "off")))) and (_neq(_get(_get(S, "cfg"), "stylePack"), "any")))) else (None))
        styleAud = ((_add(_get(pack, "audio"), " ")) if (pack) else (""))
        _push(lines, _tmpl(["overall_soundscape: ", styleAud, "Close-mic unless the style says far. Same room as the picture. ", bed, " Stereo diegetic only. No crowd. No street unless the place is outside."]))
        _push(lines, "non_diegetic_music: None.")
    return _join(lines, "\n")

def shotLabel(sh=None, cfg=None):
    st = ((((((_get(sh, "stage")) or (((_get(sh, "act")) and (_get(_get(sh, "act"), "title")))))) or (_get(sh, "phase")))) or ("shot"))
    expOf = _obj({"hj": _get(cfg, "hjExp"), "bj": _get(cfg, "bjExp"), "breast": _get(cfg, "brExp"), "sex": _get(cfg, "sxExp")})
    exp = _get(expOf, st)
    expBit = ((_add(" exp ", exp)) if (((((exp) and (_neq(exp, "off")))) and (_neq(exp, "any")))) else (""))
    faceOf = _obj({"intro": _get(cfg, "inFace"), "tease": _get(cfg, "teFace"), "hj": _get(cfg, "hjFace"), "bj": _get(cfg, "bjFace"), "breast": _get(cfg, "brFace"), "sex": _get(cfg, "sxFace"), "cum": _get(cfg, "cuFace")})
    face = _get(faceOf, st)
    faceBit = ((_add(" face ", face)) if (((((face) and (_neq(face, "off")))) and (_neq(face, "any")))) else (""))
    if _eq(st, "intro"):
        return _add("intro", faceBit)
    if _eq(st, "tease"):
        return _add(_add("tease", ((_add(" ", _get(cfg, "teaseDo"))) if (((((_get(cfg, "teaseDo")) and (_neq(_get(cfg, "teaseDo"), "any")))) and (_neq(_get(cfg, "teaseDo"), "undef")))) else (""))), faceBit)
    if _eq(st, "hj"):
        return _add(_add(_add(_add("handjob", ((_add(" ", _get(cfg, "hjGrip"))) if (((_get(cfg, "hjGrip")) and (_neq(_get(cfg, "hjGrip"), "any")))) else (""))), ((_add(" ", _get(cfg, "hjPos"))) if (((((_get(cfg, "hjPos")) and (_neq(_get(cfg, "hjPos"), "any")))) and (_neq(_get(cfg, "hjPos"), "undef")))) else (""))), expBit), faceBit)
    if _eq(st, "bj"):
        return _add(_add(_add(_add("blowjob", ((_add(" ", _get(cfg, "bjDepth"))) if (((_get(cfg, "bjDepth")) and (_neq(_get(cfg, "bjDepth"), "any")))) else (""))), ((_add(" ", _get(cfg, "bjPos"))) if (((((_get(cfg, "bjPos")) and (_neq(_get(cfg, "bjPos"), "any")))) and (_neq(_get(cfg, "bjPos"), "undef")))) else (""))), expBit), faceBit)
    if _eq(st, "breast"):
        return _add(_add(_add("breast", ((_add(" ", _get(cfg, "brKind"))) if (((_get(cfg, "brKind")) and (_neq(_get(cfg, "brKind"), "any")))) else (""))), expBit), faceBit)
    if _eq(st, "sex"):
        return _add(_add(_add(_add((("anal") if (_eq(_get(cfg, "sxKind"), "anal")) else ("sex")), ((_add(" ", _get(cfg, "sxPos"))) if (((_get(cfg, "sxPos")) and (_neq(_get(cfg, "sxPos"), "any")))) else (""))), ((_add(" bounce ", _get(cfg, "sxBounce"))) if (((((_get(cfg, "sxBounce")) and (_neq(_get(cfg, "sxBounce"), "any")))) and (_neq(_get(cfg, "sxBounce"), "none")))) else (""))), expBit), faceBit)
    if _eq(st, "cum"):
        return _add(_add(_add(_add("cum", ((_add(" ", _get(cfg, "cumWhere"))) if (((_get(cfg, "cumWhere")) and (_neq(_get(cfg, "cumWhere"), "any")))) else (""))), ((_add(" ", _get(cfg, "cuFinish"))) if (((_get(cfg, "cuFinish")) and (_neq(_get(cfg, "cuFinish"), "any")))) else (""))), ((_add(" ", _get(cfg, "cuQty"))) if (((_get(cfg, "cuQty")) and (_neq(_get(cfg, "cuQty"), "any")))) else (""))), faceBit)
    return _add(st, faceBit)

def camLabel(cam=None):
    if (not (cam)):
        return "camera —"
    dist = ((_replace(_replace(_replace(_replace(_replace(_replace(_get(cam, "d"), "ecu", "extreme close-up"), "cu", "close-up"), "mcu", "medium close-up"), "ms", "medium"), "loose", "full body"), "macro", "detail")) if (_get(DIST_NAME, _get(cam, "d"))) else (((_get(cam, "d")) or (""))))
    ang = (("POV") if (((_get(cam, "pov")) or (_test(_R("point of view|first person", "i"), ((_get(cam, "ang")) or ("")))))) else (_replace(_replace(_replace(_replace(_replace(_replace(_replace(((_get(cam, "ang")) or ("")), "straight-on front angle", "front"), "true 90° profile", "profile"), "three-quarter angle", "3/4"), "from behind the hips", "behind"), "low angle looking up the body", "low up"), "high angle looking down the torso", "high down"), "point of view, first person, looking through these eyes at the other body", "POV")))
    shortAng = (("angled") if (((_len(ang)) > (28))) else (ang))
    return _trim(_add(dist, ((_add(" · ", shortAng)) if (shortAng) else (""))))

def renderMeta():
    box = _get(document, "getElementById")("meta")
    if (((((not (box))) or ((not (_get(S, "scene")))))) or ((not (_get(S, "cfg"))))):
        if box:
            _set(box, "innerHTML", "")
        return
    cfg = _get(S, "cfg")
    n = _len(_get(S, "shots"))
    dur = _num(((_get(cfg, "dur")) or (10)))
    step = ((0) if (((n) <= (1))) else (((dur) / (n))))
    bits = _arr([])
    if ((_neq(_get(cfg, "useFem"), False)) and (_get(cfg, "mood"))):
        _push(bits, _add("mood ", _get(cfg, "mood")))
    if ((((((_neq(_get(cfg, "useFem"), False)) and (_get(cfg, "fAge")))) and (_neq(_get(cfg, "fAge"), "asref")))) and (_neq(_get(cfg, "fAge"), "any"))):
        _push(bits, _add("her ", _get(cfg, "fAge")))
    if ((((((_neq(_get(cfg, "useMan"), False)) and (_get(cfg, "manAge")))) and (_neq(_get(cfg, "manAge"), "asref")))) and (_neq(_get(cfg, "manAge"), "any"))):
        _push(bits, _add("him ", _get(cfg, "manAge")))
    if ((((((_neq(_get(cfg, "useMan"), False)) and (_get(cfg, "manSkin")))) and (_neq(_get(cfg, "manSkin"), "asref")))) and (_neq(_get(cfg, "manSkin"), "any"))):
        _push(bits, _add("skin ", _get(cfg, "manSkin")))
    if ((((((_neq(_get(cfg, "useMan"), False)) and (_get(cfg, "manCloth")))) and (_neq(_get(cfg, "manCloth"), "asref")))) and (_neq(_get(cfg, "manCloth"), "any"))):
        _push(bits, _add("his clothes ", _get(cfg, "manCloth")))
    if ((_get(cfg, "relate")) and (_neq(_get(cfg, "relate"), "off"))):
        _push(bits, _add("relate ", _get(cfg, "relate")))
    if _get(cfg, "contEnter"):
        _push(bits, "keep shot 1 look")
    if _get(cfg, "firstFrame"):
        _push(bits, "first frame")
    if _get(cfg, "hideManFace"):
        _push(bits, "hide his face")
    if ((_neq(_get(cfg, "useFem"), False)) and (_neq(_get(cfg, "fClothed"), False))):
        _push(bits, "clothed")
    if ((((_get(cfg, "useShotFix")) and (_get(cfg, "shotFixText")))) and ((not (_get(cfg, "firstFrame"))))):
        _push(bits, "stamp lock")
    if _get(cfg, "useMeme"):
        _push(bits, _add("meme x", _len(_arr([m for m in (((_get(cfg, "memes")) or (_arr([])))) if ((((m) and (_get(m, "on")))) and (_get(m, "text")))]))))
    forced = _arr([n for i, n in _enumerate(_arr(["Intro", "Tease", "HJ", "BJ", "Breast", "Sex", "Cum"])) if _get(_arr([_get(cfg, "forceIntro"), _get(cfg, "forceTease"), _get(cfg, "forceHj"), _get(cfg, "forceBj"), _get(cfg, "forceBreast"), _get(cfg, "forceSex"), _get(cfg, "forceCum")]), i)])
    if _len(forced):
        _push(bits, _add("forced ", _join(forced, "+")))
    if ((_get(cfg, "stylePack")) and (_neq(_get(cfg, "stylePack"), "off"))):
        _push(bits, _add("style ", ((_get(_get(STYLE, _get(cfg, "stylePack")), "label")) if (_get(STYLE, _get(cfg, "stylePack"))) else (_get(cfg, "stylePack")))))
    if ((_get(cfg, "artifactFix")) and (_neq(_get(cfg, "artifactFix"), "off"))):
        _push(bits, _add("artifact ", _get(cfg, "artifactFix")))
    if _neq(_get(cfg, "cutMode"), "cuts"):
        _push(bits, "one take")
    if _get(cfg, "allShot1"):
        _push(bits, "all in shot 1")
    if ((_get(cfg, "noCam")) or (_eq(_get(cfg, "useCam"), False))):
        _push(bits, "FORCE REFERENCE")
    if _get(cfg, "lockLight"):
        _push(bits, "light lock")
    if ((_get(cfg, "sceneFormat")) and (_neq(_get(cfg, "sceneFormat"), "off"))):
        _push(bits, _add("format ", _get(cfg, "sceneFormat")))
    if ((((((((((((_get(cfg, "useInBypass")) or (_get(cfg, "useTeBypass")))) or (_get(cfg, "useHjBypass")))) or (_get(cfg, "useBjBypass")))) or (_get(cfg, "useBrBypass")))) or (_get(cfg, "useSxBypass")))) or (_get(cfg, "useCuBypass"))):
        _push(bits, "pose bypass")
    if ((_get(cfg, "distAll")) and (_neq(_get(cfg, "distAll"), "off"))):
        _push(bits, _add("dist ", _get(cfg, "distAll")))
    if ((_get(cfg, "heightAll")) and (_neq(_get(cfg, "heightAll"), "off"))):
        _push(bits, _add("height ", _get(cfg, "heightAll")))
    if _neq(_get(cfg, "useMan"), False):
        _push(bits, ((_add("man ", _join(_arr([v for v in (_arr([_get(cfg, "manLook"), _get(cfg, "manBody"), _get(cfg, "manMood"), ((_add("len ", _get(cfg, "manLen"))) if (((_get(cfg, "manLen")) and (_neq(_get(cfg, "manLen"), "asref")))) else ("")), ((_add("girth ", _get(cfg, "manGirth"))) if (((_get(cfg, "manGirth")) and (_neq(_get(cfg, "manGirth"), "asref")))) else (""))])) if ((((v) and (_neq(v, "any")))) and (_neq(v, "asref")))]), " "))) or ("man on")))
    if ((((_neq(_get(cfg, "useCloth"), False)) and (_get(_get(S, "scene"), "clothesKey")))) and (_neq(_get(_get(S, "scene"), "clothesKey"), "asref"))):
        _push(bits, _add("clothes ", _get(_get(S, "scene"), "clothesKey")))
    if ((((_neq(_get(cfg, "usePlace"), False)) and (_get(_get(S, "scene"), "placeKey")))) and (_neq(_get(_get(S, "scene"), "placeKey"), "asref"))):
        _push(bits, _add("place ", _get(_get(S, "scene"), "placeKey")))
    head = ((_join(bits, " · ")) if (_len(bits)) else ("refs only on bodies and room"))
    def _cb3(sh, i):
        t = ts(shotStamp(i, n, dur))
        return _tmpl(["<div class=\"shotline\"><b>", t, "</b> ", shotLabel(sh, cfg), " · ", camLabel(_get(sh, "cam")), "</div>"])
    lines = _join(_map(_get(S, "shots"), _cb3), "")
    lock = (("<div class=\"shotline\"><b>Fix ref</b> same frame, place, pose</div>") if (_get(S, "coherence")) else (""))
    _set(box, "innerHTML", _tmpl(["<div class=\"recap\"><div>", head, "</div>", lines, lock, "</div>"]))

def renderAll():
    if (not (_get(S, "scene"))):
        _set(out, "value", "Hit New scene.")
        return
    if _get(S, "cfg"):
        syncBypassCfg(_get(S, "cfg"))
    n = _len(_get(S, "shots"))
    dur = _num(_get(_get(S, "cfg"), "dur"))
    step = ((0) if (((n) <= (1))) else (((dur) / (n))))
    parts = _arr([headerText(_get(S, "scene")), ""])
    if (((not (_get(S, "cfg")))) or (_neq(_get(_get(S, "cfg"), "useTime"), False))):
        packOne = (not ((not (_get(_get(S, "cfg"), "allShot1")))))
        if ((packOne) and (_len(_get(S, "shots")))):
            first = shotText(_get(S, "scene"), _get(_get(S, "shots"), 0), 0, n, shotStamp(0, n, dur))
            rest = _arr([shotText(_get(S, "scene"), sh, _add(i, 1), n, shotStamp(_add(i, 1), n, dur), _obj({"inner": True, "skipCam": False, "prevStage": _get(_get(_get(S, "shots"), i), "stage"), "full": True})) for i, sh in _enumerate(_slice(_get(S, "shots"), 1))])
            _push(parts, _join(_concat(_arr([first]), rest), " "), "")
        else:
            for i, sh in _enumerate(_get(S, "shots")):
                _push(parts, shotText(_get(S, "scene"), sh, i, n, shotStamp(i, n, dur)), "")
    else:
        if _get(_get(S, "shots"), 0):
            _push(parts, actLine(_get(S, "scene"), _get(_get(S, "shots"), 0)))
    _push(parts, footerText())
    _set(out, "value", _join(parts, "\n"))
    renderMeta()
    try:
        _get(localStorage, "setItem")("h3studio_last", _get(out, "value"))
    except Exception as _caught:
        e = _obj({"message": _str(_caught), "stack": ""})
        pass

def makeShot(scene=None, phaseName=None, cfg=None):
    b = bandForPhase(phaseName, _get(cfg, "intensity"))
    start = pick(((_get(_get(_get(scene, "act"), "start"), b)) or (_get(_get(_get(scene, "act"), "start"), "mid"))))
    doing = pick(((_get(_get(_get(scene, "act"), "act"), b)) or (_get(_get(_get(scene, "act"), "act"), "mid"))))
    if (((not (_get(cfg, "gag")))) and (_test(_R("gag|throat|choke|buried", ""), _add(doing, start)))):
        doing = pick(_get(_get(_get(scene, "act"), "act"), "mid"))
        start = pick(_get(_get(_get(scene, "act"), "start"), "mid"))
    if (((not (_get(cfg, "spit")))) and (_test(_R("spit|slobber|drool|sloppy", ""), doing))):
        doing = pick(_get(_get(_get(scene, "act"), "act"), "mid"))
    if _eq(phaseName, "notch"):
        doing = "almost still. Show the join. Tiny movement only."
    if _eq(phaseName, "deep"):
        doing = "stay buried. Grind or clench. Do not turn it into a pounding montage."
    if _eq(phaseName, "after"):
        doing = "no new thrusting. Breath, hands, leak or spit, bodies still in the same position."
    return _obj({"phase": phaseName, "band": b, "mood": pick(_get(MOOD, b)), "start": start, "doing": doing, "hands": ((pick(HANDS)) if (((_neq(_get(cfg, "useSex"), False)) and (_get(cfg, "hands")))) else (None)), "rough": ((pick(ROUGH)) if (((_neq(_get(cfg, "useSex"), False)) and (_get(cfg, "rough")))) else (None)), "kiss": None, "eyes": ((pick(EYES)) if (_neq(_get(cfg, "useSex"), False)) else (None)), "finish": ((finishLine(cfg, _get(scene, "subs"), phaseName)) if (_neq(_get(cfg, "useSex"), False)) else ("")), "cam": camera(cfg, b), "audio": ((pick(_get(AUDIO, b))) if (((_neq(_get(cfg, "useTime"), False)) and (((_eq(_get(cfg, "audio"), "on")) or (_eq(_get(cfg, "audio"), True)))))) else (None)), "talk": ((pick(_get(TALK, b))) if (((_neq(_get(cfg, "useSex"), False)) and (_get(cfg, "talk")))) else (None))})

def newScene():
    try:
        _set(S, "cfg", resolveAnys(applyFormat(cfgNow())))
        if _get(S, "forceMode"):
            _set(_get(S, "cfg"), "mode", _get(S, "forceMode"))
        _set(S, "prefer", None)
        _set(S, "coherence", False)
        subs = namePeople(readCast())
        stages = enabledStages(_get(S, "cfg"))
        first = _get(stages, 0)
        act = actForStage(first, subs, _get(S, "cfg"))
        p = posForStage(first, act, _get(S, "cfg"))
        _set(S, "scene", _obj({"subs": subs, "act": act, "pos": _get(p, "line"), "posKey": _get(p, "key"), "roles": assignRoles(act, subs), "stages": stages, "clothesKey": (("asref") if (_eq(_get(_get(S, "cfg"), "useCloth"), False)) else (resolveKey(_get(_get(S, "cfg"), "clothes"), CLOTHES))), "placeKey": (("asref") if (_eq(_get(_get(S, "cfg"), "usePlace"), False)) else (resolveKey(_get(_get(S, "cfg"), "place"), PLACE))), "clothMess": (("asref") if (_eq(_get(_get(S, "cfg"), "useCloth"), False)) else (_get(_get(S, "cfg"), "clothMess"))), "placeLight": (("asref") if (_eq(_get(_get(S, "cfg"), "usePlace"), False)) else (_get(_get(S, "cfg"), "placeLight")))}))
        buildShots(False)
        renderAll()
    except Exception as _caught:
        err = _obj({"message": _str(_caught), "stack": ""})
        box = _get(document, "getElementById")("out")
        if box:
            _set(box, "value", _add(_add(_add("Generate error: ", ((_get(err, "message")) if (((err) and (_get(err, "message")))) else (err))), "\n"), ((_get(err, "stack")) if (((err) and (_get(err, "stack")))) else (""))))
        _get(console, "error")(err)

def buildShots(keepAct=None):
    cfg = _get(S, "cfg")
    stages = ((_get(_get(S, "scene"), "stages")) if (((_get(_get(S, "scene"), "stages")) and (_len(_get(_get(S, "scene"), "stages"))))) else (enabledStages(cfg)))
    list = ((_arr([_get(stages, 0)])) if (_eq(_get(cfg, "mode"), "single")) else (stages))
    camPre = _obj({"intro": "in", "tease": "te", "hj": "hj", "bj": "bj", "breast": "br", "sex": "sx", "cum": "cu"})
    phaseMap = _obj({"intro": "notch", "tease": "enter", "hj": "mid", "bj": "mid", "breast": "mid", "sex": "mid", "cum": "finish"})
    _set(S, "shots", _arr([]))
    for i, stage in _enumerate(list):
        act = ((_get(_get(S, "scene"), "act")) if (((keepAct) and (_eq(i, 0)))) else (actForStage(stage, _get(_get(S, "scene"), "subs"), cfg)))
        p = posForStage(stage, act, cfg)
        if _eq(i, 0):
            _set(_get(S, "scene"), "act", act)
            _set(_get(S, "scene"), "pos", _get(p, "line"))
            _set(_get(S, "scene"), "posKey", _get(p, "key"))
            _set(_get(S, "scene"), "roles", assignRoles(act, _get(_get(S, "scene"), "subs")))
        sh = makeShot(_obj({**_spread(_get(S, "scene")), "act": act, "pos": _get(p, "line"), "posKey": _get(p, "key"), "roles": assignRoles(act, _get(_get(S, "scene"), "subs"))}), ((_get(phaseMap, stage)) or ("mid")), cfg)
        _set(sh, "idx", i)
        _set(sh, "stage", stage)
        _set(sh, "act", act)
        _set(sh, "pos", _get(p, "line"))
        _set(sh, "posKey", _get(p, "key"))
        _set(sh, "cam", stageCam(((_get(camPre, stage)) or ("bj")), cfg, i))
        _set(sh, "roles", assignRoles(act, _get(_get(S, "scene"), "subs")))
        if ((_neq(_get(cfg, "useTime"), False)) and (((_eq(_get(cfg, "audio"), "on")) or (_eq(_get(cfg, "audio"), True))))):
            _set(sh, "audio", ((_get(AUDIO_STAGE, stage)) or (_get(AUDIO_STAGE, "sex"))))
        if ((_eq(stage, "intro")) or (_eq(stage, "tease"))):
            _set(sh, "finish", "")
            _set(sh, "hands", None)
            _set(sh, "rough", None)
        _push(_get(S, "shots"), sh)

def rerollCam():
    if (not (_get(S, "scene"))):
        return newScene()
    _set(S, "cfg", cfgNow())
    camPre = _obj({"intro": "in", "tease": "te", "hj": "hj", "bj": "bj", "breast": "br", "sex": "sx", "cum": "cu"})
    _set(S, "shots", _arr([_obj({**_spread(sh), "cam": stageCam(((_get(camPre, _get(sh, "stage"))) or ("bj")), _get(S, "cfg"), i)}) for i, sh in _enumerate(_get(S, "shots"))]))
    renderAll()

def rerollAct():
    if (not (_get(S, "scene"))):
        return newScene()
    act = pickAct(_get(_get(S, "scene"), "subs"), _get(S, "cfg"))
    p = posLine(act, _get(_get(S, "cfg"), "posLock"))
    _set(_get(S, "scene"), "act", act)
    _set(_get(S, "scene"), "pos", _get(p, "line"))
    _set(_get(S, "scene"), "posKey", _get(p, "key"))
    _set(_get(S, "scene"), "roles", assignRoles(act, _get(_get(S, "scene"), "subs")))
    def _cb4(sh, _i):
        ns = makeShot(_get(S, "scene"), _get(sh, "phase"), _get(S, "cfg"))
        _set(ns, "cam", _get(sh, "cam"))
        return ns
    _set(S, "shots", _map(_get(S, "shots"), _cb4))
    renderAll()

def rerollFin():
    if (not (_get(S, "scene"))):
        return newScene()
    _set(S, "shots", _arr([_obj({**_spread(sh), "finish": finishLine(_get(S, "cfg"), _get(_get(S, "scene"), "subs"), _get(sh, "phase"))}) for sh in (_get(S, "shots"))]))
    renderAll()

def rerollAud():
    if (not (_get(S, "scene"))):
        return newScene()
    _set(S, "shots", _arr([_obj({**_spread(sh), "audio": ((((_get(AUDIO_STAGE, _get(sh, "stage"))) or (_get(AUDIO_STAGE, "sex")))) if (_get(_get(S, "cfg"), "audio")) else (None)), "talk": ((pick(_get(TALK, _get(sh, "band")))) if (_get(_get(S, "cfg"), "talk")) else (None))}) for sh in (_get(S, "shots"))]))
    renderAll()

def quick(kind=None):
    def _fn5(id, on):
        el = _get(document, "getElementById")(id)
        if el:
            _set(el, "checked", (not ((not (on)))))
    setc = _fn5
    def _fn6(id, val):
        el = _get(document, "getElementById")(id)
        if el:
            _set(el, "value", val)
    setv = _fn6
    parts = ((kind) if (_is_array(kind)) else (_arr([_x for _x in (_split(_str(kind), "+")) if _x])))
    has = (lambda k: _includes(parts, k))
    combo = ((_len(parts)) > (1))
    setc("useIntro", has("intro"))
    setc("useTease", has("tease"))
    setc("useHj", has("hj"))
    setc("useBj", has("bj"))
    setc("useBreast", has("breast"))
    setc("useSex", has("sex"))
    setc("useCum", has("cum"))
    if combo:
        setv("mode", "seq")
    else:
        setv("mode", "single")
    fields = _obj({"intro": _arr(["introDo", "inLook", "inFace", "inDist", "inHeight", "inAngle", "inMove", "inSpeed"]), "tease": _arr(["teaseDo", "teLook", "teFace", "teDist", "teHeight", "teAngle", "teMove", "teSpeed"]), "hj": _arr(["hjPos", "hjGrip", "hjLook", "hjTempo", "hjFace", "hjExp", "hjDist", "hjHeight", "hjAngle", "hjMove", "hjSpeed"]), "bj": _arr(["bjPos", "bjDepth", "bjLook", "bjFace", "bjExp", "bjWet", "bjTempo", "bjHands", "bjDist", "bjHeight", "bjAngle", "bjMove", "bjSpeed"]), "breast": _arr(["brKind", "brLook", "brFace", "brExp", "brDist", "brHeight", "brAngle", "brMove", "brSpeed"]), "sex": _arr(["sxKind", "sxPos", "sxBounce", "sxLook", "sxFace", "sxExp", "sxDist", "sxHeight", "sxAngle", "sxMove", "sxSpeed"]), "cum": _arr(["cumWhere", "cuQty", "cuLook", "cuFace", "cuDist", "cuHeight", "cuAngle", "cuMove", "cuSpeed"])})
    for k in parts:
        _for_each(((_get(fields, k)) or (_arr([]))), (lambda id: setv(id, "any")))
    setv("stylePack", "off")
    setv("mood", "any")
    if ((_get(document, "getElementById")("useCloth")) and (_get(_get(document, "getElementById")("useCloth"), "checked"))):
        setv("clothes", "any")
    if ((_get(document, "getElementById")("usePlace")) and (_get(_get(document, "getElementById")("usePlace"), "checked"))):
        setv("place", "any")
    if ((((((has("bj")) or (has("hj")))) or (has("sex")))) and (_includes(_arr(["soloF", "soloM", "ff", "fff"]), gv("cast", "fm")))):
        setv("cast", "fm")
        if _eq(_typeof(toggleCustom), "function"):
            toggleCustom()
    if ((((has("intro")) or (has("tease")))) and (_eq(gv("cast", "fm"), "soloM"))):
        setv("cast", "soloF")
    _set(S, "forceStages", _slice(parts))
    _set(S, "forceMode", (("seq") if (combo) else ("single")))
    newScene()
    _set(S, "forceStages", None)
    _set(S, "forceMode", None)

def randStages(n=None):
    pool = _arr(["intro", "tease", "hj", "bj", "breast", "sex", "cum"])
    out = _arr([])
    for i in _range(0, n):
        _push(out, pick(pool))
    return out

def anyActFields(parts=None):
    def _fn7(id, val):
        el = _get(document, "getElementById")(id)
        if el:
            _set(el, "value", val)
    setv = _fn7
    fields = _obj({"intro": _arr(["introDo", "inLook", "inFace", "inDist", "inHeight", "inAngle", "inMove", "inSpeed", "inRH", "inLH"]), "tease": _arr(["teaseDo", "teLook", "teFace", "teDist", "teHeight", "teAngle", "teMove", "teSpeed", "teRH", "teLH"]), "hj": _arr(["hjPos", "hjGrip", "hjLook", "hjFace", "hjExp", "hjTempo", "hjDist", "hjHeight", "hjAngle", "hjMove", "hjSpeed", "hjRH", "hjLH"]), "bj": _arr(["bjPos", "bjDepth", "bjLook", "bjFace", "bjExp", "bjWet", "bjTempo", "bjHands", "bjDist", "bjHeight", "bjAngle", "bjMove", "bjSpeed", "bjRH", "bjLH"]), "breast": _arr(["brKind", "brLook", "brFace", "brExp", "brDist", "brHeight", "brAngle", "brMove", "brSpeed", "brRH", "brLH"]), "sex": _arr(["sxKind", "sxPos", "sxBounce", "sxLook", "sxFace", "sxExp", "sxDist", "sxHeight", "sxAngle", "sxMove", "sxSpeed", "sxRH", "sxLH"]), "cum": _arr(["cumWhere", "cuQty", "cuFinish", "cuLook", "cuFace", "cuDist", "cuHeight", "cuAngle", "cuMove", "cuSpeed", "cuRH", "cuLH"])})
    for k in parts:
        _for_each(((_get(fields, k)) or (_arr([]))), (lambda id: setv(id, "any")))
    setv("stylePack", "off")
    setv("talkTrack", "any")
    setv("m2Do", "any")
    setv("f2Do", "any")

def goThree(parts=None, allOn=None):
    def _fn8(id, on):
        el = _get(document, "getElementById")(id)
        if el:
            _set(el, "checked", (not ((not (on)))))
    setc = _fn8
    def _fn9(id, val):
        el = _get(document, "getElementById")(id)
        if el:
            _set(el, "value", val)
    setv = _fn9
    if allOn:
        for id in _arr(["useIntro", "useTease", "useHj", "useBj", "useBreast", "useSex", "useCum", "useFem", "useMan", "useCloth", "usePlace"]):
            setc(id, True)
        for id in _arr(["mood", "manLook", "manBody", "manMood", "manAge", "manSkin", "manCloth", "fAge", "relate", "manLen", "manGirth", "fBreast", "fHeight", "fFrame", "fAss", "clothes", "clothMess", "place", "placeLight", "talkTrack", "m2Do", "f2Do"]):
            setv(id, "any")
        setv("stylePack", "off")
    anyActFields(parts)
    if ((any(((_eq(k, "bj")) or (_eq(k, "sex"))) for k in (parts))) and (_includes(_arr(["soloF", "soloM", "ff", "fff"]), gv("cast", "fm")))):
        setv("cast", "fm")
        if _eq(_typeof(toggleCustom), "function"):
            toggleCustom()
    setv("mode", "seq")
    _set(S, "forceStages", _slice(parts))
    _set(S, "forceMode", "seq")
    newScene()
    _set(S, "forceStages", None)
    _set(S, "forceMode", None)

def refRandom():
    goThree(randStages(3), False)

def fullRandom():
    goThree(randStages(3), True)

def fixCoherence():
    if (not (_get(S, "scene"))):
        return newScene()
    _set(S, "coherence", True)
    if ((_get(S, "shots")) and (_len(_get(S, "shots")))):
        cam0 = _get(_get(_get(S, "shots"), 0), "cam")
        def _cb10(sh, i):
            _set(sh, "cam", ((cam0) if (_eq(i, 0)) else (((_get(sh, "cam")) or (cam0)))))
            return sh
        _set(S, "shots", _map(_get(S, "shots"), _cb10))
    renderAll()

def fixReference():
    if (not (_get(S, "scene"))):
        newScene()
    _set(S, "refFix", True)
    if ((((((_get(S, "scene")) and (_get(_get(S, "scene"), "subs")))) and (_get(_get(_get(S, "scene"), "subs"), 0)))) and ((not (_get(_get(_get(_get(S, "scene"), "subs"), 0), "name"))))):
        _set(_get(S, "scene"), "subs", namePeople(_get(_get(S, "scene"), "subs")))
    renderAll()
    _get(meta, "insertAdjacentHTML")("beforeend", " <span class=\"chip\">reference bound</span>")

def seqKeep():
    if (not (_get(S, "scene"))):
        return newScene()
    _set(S, "cfg", resolveAnys(applyFormat(cfgNow())))
    _set(_get(S, "cfg"), "mode", "seq")
    _set(_get(S, "scene"), "clothesKey", resolveKey(_get(_get(S, "cfg"), "clothes"), CLOTHES))
    _set(_get(S, "scene"), "placeKey", resolveKey(_get(_get(S, "cfg"), "place"), PLACE))
    _set(_get(S, "scene"), "clothMess", _get(_get(S, "cfg"), "clothMess"))
    _set(_get(S, "scene"), "placeLight", _get(_get(S, "cfg"), "placeLight"))
    buildShots(True)
    renderAll()

