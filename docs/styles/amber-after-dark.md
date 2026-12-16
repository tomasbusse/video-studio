# Style: Amber After Dark

Written by Astra (GPT-6.3) on 14 Dec 2026 with `tools/style_guide.py`. Astra watched the style reference Tomas chose
for the music video "I've Been Waiting for the Weekend" (a 1989 pop video, 5:37). The reference stays on the Mac and
is never copied: we take its light, camera and editing, never its story, imagery, cast or places. Astra's full
answer, with 16 shot prompts, is in R2 under `work/mv-weekend/style-guide/weekend-style.json` and `.md`. It cost
$1.46.

Astra wrote the look for 4:3, like the reference. We make 16:9 and 9:16 as usual, so the blocks below say 16:9.

## In one breath

Deep blue shadows, glowing golden light and soft, expressive faces give this the feel of an old film. The camera
follows people through the story and gets closer as the music builds. Our version keeps the dramatic light and puts
the singer in motion.

## Look

- **Film**: a late-1980s narrative pop video, with the softness of a film print transferred to video.
- **Colour**: two worlds. Warm amber, copper, burnt orange, wine red and cream for about two thirds of the film. Midnight blue, slate and blue-grey for the cool passages, with small warm highlights. The colour changes between scenes, not inside a shot.
- **Light**: strong, directional and motivated by lights you can see. Warm backlight gives glowing edges to hair, shoulders and fabric, and a soft fill keeps the eyes readable. Pools of light sit in a lot of darkness; practical lights bloom almost to white; there is some haze, light shafts and flare.
- **Contrast**: near-black shadows and bright highlights, with soft transitions on faces. No HDR detail in every corner.
- **Lenses**: 28-35 mm for places, 40-55 mm for action, 65-100 mm for faces. Backgrounds go soft in portraits, often with big glowing bokeh.
- **Texture**: gentle diffusion, slightly soft edges, fine grain, soft motion blur and halation. Never scratched, noisy or glitchy.

## Camera and editing

- **Camera time**: about 45% still or nearly still, 35% smooth pans, tilts and dollies, and 20% energetic following or handheld.
- **Height**: faces at eye level or a little below. Now and then a very low (0.4-0.8 m) or high (3-6 m) view gives a lift.
- **Typical moves**: start wide or behind something and discover a face; start close and pull back to reveal the group. People walk at the lens, turn through profile or leave the frame. The camera follows with a slight human delay.
- **Speeds**: slow dollies 0.3-0.7 m/s, walking tracks 1.5-2 m/s, running 3-4 m/s, cycling 4-5 m/s. Arcs of 60-120 degrees, never spinning.
- **Cuts**: the reference averages about 2.5 s a shot, with long holds in quiet parts and 0.6-2 s cuts when the music is full. It cuts on drum entrances, vocal phrases and finished gestures, not on every beat. Mostly straight cuts, a few 1-2 s dissolves, and a fade at the end. No speed ramps, stutter edits or digital transitions.

## Performance

- The lead acts for long stretches without singing; on-screen singing is about a quarter of the reference.
- Our rule: he sings only in short moving close-ups with his mouth clearly visible. His eyes follow where he is going or meet his friends, never the lens. Friends cheer and dance; they never sing the lyrics.

## Do

- Use darkness as part of the picture.
- Light faces with a soft key and give the hair and shoulders a brighter backlight.
- Keep cool blue night apart from copper and amber light, and warm up as the story reaches its happy end.
- Build depth with a foreground: desks, rain, tree trunks passing, shoulders, glowing bulbs.
- Let the actor's movement lead the camera.
- Give every shot one physical action with a clear start and end pose.
- End on a long, widening view.

## Don't

- No reproduction of the reference's story, images, cast or places.
- No singing straight to the lens, no singing in wide shots, and no crowd lip sync.
- No glossy commercial look, HDR, skin smoothing or cyan-and-orange grade.
- No constant gimbal floating, 360 spins or aggressive shake.
- No speed ramps, crash zooms, glitches, light-leak transitions or wipes.
- Nothing hiding the singer's mouth while he sings: no foreground objects, extreme profile or rain streaks.
- No text or logos made by the video model.

## Video prompt block (16:9)

> Look ("Amber After Dark"): a live-action narrative pop video with a late-1980s film-transfer look, 16:9. Deep
> blue-grey shadows or rich amber and copper light, luminous cream highlights, strong directional backlight on hair
> and shoulders, soft readable fill on faces, subtle haze. Bright practical lights bloom with gentle halation; fine
> grain, soft optical diffusion, natural motion blur. Large parts of the frame stay dark. Not glossy modern
> photography: no HDR, no razor-sharp digital edges, no skin smoothing, no cyan-and-orange grade. Physical dolly,
> pan or restrained handheld moves with a slight human delay; no speed ramps, crash zooms or transitions.

## Picture prompt block (for Codex reference pictures)

> Live-action 16:9 photographic film still, late-1980s narrative pop-video texture. Deep blue-grey or warm copper
> shadows, amber practical lights, luminous hair edges, softly modelled natural skin, gentle optical diffusion, fine
> grain and restrained highlight bloom. Layered foreground and background, expressive candid movement, realistic
> proportions, no lettering or logos.
