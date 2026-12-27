
![geogame](assets/header.png)

# geogame

A small retro pixel-art game for learning geography.

Pick the whole world or a continent, then a mode. Both games run until you press `Esc`:

- **Find it:** the game names a country and you click it on the map.
- **Name it:** the game shows a country's outline and you type its name.
- **Explore:** no questions, click any country to see its name.

## run

Requires [uv](https://docs.astral.sh/uv/). 

```sh
uv sync # once
uv run geogame
```

- **Map:** scroll to zoom, drag with the left mouse button to move.
- **Projection:** switch between Mercator, Miller, Robinson, Equal Earth and a globe with
  P, in the menu or during a game. While typing an answer, use Ctrl+P or Cmd+P instead.
  A short text says what is special about each. The choice is remembered. Drag the
  globe to turn it.
- **Region:** use the buttons at the top or keys 1 to 6; 0 is the whole world. The region
  picked in the menu decides which countries a game asks for. After that
  the buttons only move the map. When playing a continent, all others stay greyed out.
  When playing the world or exploring, everything but the picked region is.
- **Language:** switch between English and German with L, in the menu or during a game.
  While typing an answer, use Ctrl+L or Cmd+L instead. The choice is remembered and
  applies to all texts, country names and typed answers.
- **Answers:** press Enter to submit. Case, accents and punctuation don't matter, and
  common other names such as "UK" work. Small typos are fine in names of five or more
  letters, unless they could mean another country. Submit nothing to see the solution.
- **Esc:** back to the menu, and from there quit.

Missed countries come back a few questions later. From two right answers in a row, your
streak shows next to the score.
