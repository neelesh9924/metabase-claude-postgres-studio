# The look

One file for all six studios (Website Studio, Job Studio, LinkedIn Studio, the Metabase studio, Reverse Engineer, Cloud
Studio), copied as it is beside `static/brand.css` and `static/brand.js`. Read it before changing a studio's page.

The owner asked for this on 27 Nov 2026: "make all apps ui interactive and attractive like the websites we make in
website studio, something like a production public facing good ui … why cant we have beautiful looking UI apart from the
UI slop". The first try, a shared colour, fonts and cards, was not enough. On 28 Nov 2026 they said: "faaaah, still feels
boring, how we innovated for one pour and other templates in our website studio was phenomenal, images, animations,
illustrations".

So every studio clears the bar Website Studio's designs clear (its own guideline, `docs/the-bar.md`, set by cafebleu.in),
adapted below for an app someone uses every day.

## The marks

1. **The studio's colour floods the page.** The menu sits on the studio's deep ground. Every page's top is a band of its
   colour (a flood) with the studio's own edge into the page. At least one more band sits on the page: the pale
   `--flood-soft`, or a second flood.
   - Fails: a near-white page with the colour only on buttons and rings.
2. **Its own illustrations.** Each meaning has its sticker in `art/`, drawn by ChatGPT in the one style below: each tab,
   each page, each state. They appear in the menu, on page tops, in a status choice, in empty states, and wherever a
   thing changes. Its icons may stay for small tools, but the art carries the page.
   - A sticker never covers text, a control or content, at any width from 393 to 1920 and in every state, a top
     condensed by the scroll included. It sits wholly inside its band's own ground, clear of the band's edge with a
     little room, and never touches the edge or the page below: the band grows, or gives it room, as needed. Wherever a
     sticker and an edge could ever meet, the sticker paints above the edge, so it is never cut. A sticker takes no
     pointer (`pointer-events: none`), so nothing under it is ever blocked.
   - Fails: line icons in tinted squares, and nothing drawn.
3. **A moment to remember.** At least one crafted interaction per studio that belongs to its trade. In Job Studio,
   Applied stamps the job's head and sends a paper plane off, and Your numbers draws the hunt as a path through the tabs'
   stickers, each count counting up on a seal.
4. **Things as objects, not rows.** Draw the things the studio handles as objects. In Job Studio, a job is a ticket
   with its rank on a stub. A company has a monogram disc made from its name, never a logo fetched. A state is a rubber
   stamp. A figure sits on a seal. A round is a calendar page.
5. **Type with a voice.** Bricolage Grotesque is the display face, the system's Segoe is the text face, and there is a
   real jump in size between them. Caveat is the accent voice, at most once a screen.
6. **Motion that tells.**
   - The page changes as one, and where you are in the menu slides to its new place.
   - Lists rise in turn and gauges fill.
   - Figures count up, lines draw themselves in and stamps land.
   - Stickers float and drift up as their page scrolls away.
   - A decorative loop (a sticker's float, a bob, a twinkle) stops within 5 seconds and then rests (WCAG 2.2.2). Motion
     the reader drives, a scroll, may run while they scroll, and a status, such as the busy pulse, as long as its work.
   - Motion uses transform and opacity only, and all of it is still under `prefers-reduced-motion`.
   - Fails: only fade-ins.
7. **It fills the window.** Pages are fluid, with no big empty side at 1920 px: cards across the page, and a scene where
   a pane would be empty. Paragraphs keep to about 75 characters a line. At 393 px a page is as crafted as at 1920.
8. **Words that are true.** A note says only what the page knows ("312 jobs in Listed", "Next round: Mon, 3 Feb"), or
   how to use it. There is no praise, score or count of the studio's own making.
9. **For everyone.** WCAG 2.2 AA in both themes, a keyboard, the page's CSP (no inline style), nothing from outside the
   PC.

## Instant fails

- a near-white page with the colour only on buttons;
- a page with no drawing of the studio's own;
- an empty pane at a wide window (a big blank side);
- only fade-ins, or motion that does not stop under reduced motion;
- a decorative loop that runs on past 5 seconds;
- a sticker over text, a control, content or its band's edge, or one cut by the edge;
- one font for everything;
- invented words, praise or figures;
- colours that code reads written as `color-mix()` (charts and contrast checks read them).

## The checklist

Every one must be a yes, at 1920, 1440 and 393, light and dark:

1. Does the studio's colour flood the menu, the page's top and one more band?
2. Does every tab, page and empty state carry the studio's own sticker?
3. Is there a moment someone would stop for, fitting the trade, still under reduced motion?
4. Are the main things drawn as objects (tickets, seals, stamps, cards with a mark), not plain rows?
5. Two type voices with a real jump in size, and the hand at most once a screen?
6. Beyond rising: does something turn, slide, count, draw or land, is all of it still under reduced motion, and does
   every decorative loop rest within 5 seconds?
7. At 1920, is there no big empty side, and are lines 75 characters at most?
8. Is every word true and from the page's own data?
9. AA in both themes, a keyboard all the way, no console error?

## The shared layer

`brand.css` and `brand.js` set how things look, never where a studio's panes go. Each studio's own stylesheet holds its
layout and its own parts.

**Colours**
- A studio names itself on `<html data-studio="…">` and gives three colours: `--brand`, `--accent-dark` and `--ground`.
- Every other colour is made from those three by `dev/brand_tokens.py` and written into brand.css as plain hex.
- That script also checks every pair that carries words at AA, for all six studios in both themes.
- To change a colour, change the script, run it, and paste its rows.

**Opt-ins on `<html>`**
- `data-scroll="panes"`: the page never scrolls, its panes do.
- `data-narrow="pull"`: under 1180 px the menu pulls out from a bar.
- Where you are: `aria-current` set to `"true"` or `"page"`.

**Classes**
- `.flood` and `.edged`: a band of the colour with the studio's edge. Each studio's edge is dealt: Website scallops,
  Job a wave, LinkedIn a zigzag, Metabase torn paper, Reverse Engineer a gear's teeth, Cloud a cloud's bumps.
- `.flood-top`: a page's top, holding `.flood-words`, `.flood-title`, `.flood-lede`, `.flood-figures` and `.flood-art`.
- `.sticker`: one drawing, sized by `--size` and tilted by `--tilt`. Add `.floats` to make it bob twice and rest, and
  `.pops` to make it come in with a turn. Put `.drifts` on the sticker's holder so it drifts up as its page scrolls.
- `.seal`: a figure on a scalloped round.
- `.stamp`: a state, its ink set by `--ink`. Add `.lands` to set it down.
- `.hand`: a note in Caveat, with an arrow from `brand.js`.
- `.view-turn`: the area that changes between pages.

**Right-click options**
- Every thing with buttons of its own (a card, a row, a tile, a file) opens a list of those same actions on a
  right-click, in the same words and run by the same code: one action, one way.
- Delete comes last, in red, and goes where the studio's own Delete goes: to the Trash where the studio has one, with
  the same confirmation. Nothing outside this PC is deleted from a right-click that a button can't already delete.

**brand.js**
- `enter`: the first few rise in turn.
- `fill`: gauges fill.
- `art(name, classes)`: a sticker, found beside brand.js, so a studio served from a folder (Cloud Studio's `page/`)
  finds it too.
- `count`: figures count up. The figure drawn is aria-hidden, and its words are in an `.sr-only` beside it.
- `draw`: `<path pathLength="1">` draw in.
- `arrow(way)`: a hand-drawn arrow, pointing left, right or down.
- `land(stamp)`: a stamp lands.
- `fly(from, name)`: a sticker flies off.
- `menu(root, selector, options)`: a thing's options on a right-click, the menu key or Shift+F10 (`.ctx-menu`).
  `options(el)` lists `{ label, run, danger, disabled }` and `"-"` for a line. A field, a link and picked words keep
  the browser's own menu.
- `turn(update)`: a page changes as one. The page changes at once, so whatever is under the pointer can be pressed
  right away (a browser's view transition swallows every press while it plays, so none is used), then each
  `.view-turn` area rises in. Under reduced motion it only changes.

## The art

Draw the art with ChatGPT's image tool through the Codex CLI, signed in under the Codex home the studio's own settings
name (its `CODEX_HOME`), never another sign-in found on the PC.
- **One sheet, one image.** Make one sheet holding all the studio's stickers. That is one image per call and three at
  most per request, because each image spends the owner's allowance.

Ask for this style word for word, then list the stickers by row:

> Draw ONE image: a sheet of twelve die-cut stickers for a ‹studio's trade› desktop app, laid out in a 4 by 3 grid (four
> across, three down) on a perfectly flat, solid, uniform mid-grey background (#9AA39E), with wide even gaps of
> background between the stickers and around the edges. Every sticker the same visual size, centred in its cell. No
> text, no letters, no numbers, no labels anywhere, not even on the calendar, the chart or the paper.
>
> All twelve share ONE style, as one family: each sticker is a single object, illustrated in a flat modern vector style
> with soft smooth gradient shading (slightly lighter at the top), bold rounded friendly shapes, thick confident forms,
> little fine detail and crisp clean edges, the way a polished app icon is drawn; each object is surrounded by one thick,
> even, pure-white die-cut border that follows its outline closely. Bright, warm and cheerful colours: ‹the studio's
> colour and its deep ground›, sunflower yellow (#F7C548), coral (#FF7A59), cream paper (#FFF6E3), with each object's own
> colour as said below. No drop shadows, no glow, no outlines in black, no texture on the background, no photo realism.
>
> Use your image generation tool exactly once. Do not save, copy or move the image anywhere and do not run any commands;
> do not generate a second image. When the image is made, reply with the single word done.

Run it as `codex exec --skip-git-repo-check --ephemeral -C <empty folder> "<prompt>" < /dev/null`, then take the PNG
from `generated_images\<session id>\`.

**Cut the stickers apart:**
1. Find each sticker as the pieces that stand out of the flat ground, grouped by the grid's cell.
2. Take its mask from rembg (in a Python environment of its own, model `isnet-general-use`), joined with the ground's
   own. On 28 Nov 2026, rembg alone kept 12% of a flat bookmark.
3. Make every pixel of its edge white, so the die-cut border is clean, and trim it.
4. Save it as WebP at quality 84, 360 px on its longest side (about twice its largest size on a page, 10 to 20 KB).

Name each `art/<meaning>.webp`, after the tab's or page's id.

Job Studio's twelve, 28 Nov 2026:
- listed: a magnifier over a briefcase;
- interested: a bookmark with a star;
- referral: a handshake;
- applied: a paper plane with its trail;
- scheduled: a calendar page with a pin;
- rejected: a crumpled ball of paper;
- taken: a notice torn from its pin;
- unsuited: a puzzle piece that won't fit;
- prep: a mug, a notebook and a pencil;
- numbers: a rising chart;
- resume: a page with a pen;
- settings: a key with its tag.
