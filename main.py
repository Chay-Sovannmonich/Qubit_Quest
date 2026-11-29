"""Start Qubit Quest.

    python main.py              # start at the first level
    python main.py --level 3-1  # jump to a level
    python main.py --no-intro   # skip the title screen

The game also runs in the browser via pygbag (see README). The game loop is async so the
browser gets control back every frame. Keep nothing after the asyncio.run(main()) line.
"""
import numpy  # noqa: F401  imported first: pygbag needs numpy loaded before other packages
import argparse
import asyncio
import pygame

from game.level import all_levels
from game.state import GameState


async def main():
    parser = argparse.ArgumentParser(description="Qubit Quest")
    parser.add_argument("--level", help="level id to start at, e.g. 3-1")
    parser.add_argument("--no-intro", action="store_true", help="skip the title screen")
    args, _ = parser.parse_known_args()   # ignore unknown args (pygbag may pass its own)

    levels = all_levels()
    ids = [lv.id for lv in levels]
    start = ids.index(args.level) if args.level in ids else 0

    from game.app import App  # imported here so the tests never need Pygame
    # --level jumps straight into that level; otherwise the world map comes first
    await App(GameState(levels, start), intro=not args.no_intro, start_on_map=args.level not in ids).run()


asyncio.run(main())
# don't put anything after this line
