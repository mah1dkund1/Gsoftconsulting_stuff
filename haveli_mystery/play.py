"""Play in the terminal, without any AI:  python play.py"""

from pathlib import Path

from game.case_loader import load_case
from game.engine import Game, GameError, Status

CASE_PATH = Path(__file__).parent / "cases" / "andheri_haveli.json"

HELP = """Commands:
  search <place>       examine <clue>
  question <suspect>   check <suspect>   (check an alibi)
  accuse <suspect>     then: confirm or cancel
  look                 places, suspects, clues found and oil left
  help, quit"""


def describe_game(game: Game) -> str:
    places = ", ".join(location.id for location in game.case.locations)
    suspects = ", ".join(f"{suspect.id} ({suspect.name})" for suspect in game.case.suspects)
    clues = ", ".join(clue.id for clue in game.case.clues if clue.id in game.found) or "none yet"
    return f"Places:   {places}\nSuspects: {suspects}\nClues:    {clues}\nOil left: {game.oil_left}"


def describe_ending(game: Game) -> str:
    solution = game.reveal_solution()
    first_line = "You were right." if game.status == Status.WON else "You accused the wrong person."
    return f"{first_line} It was {solution['culprit']}.\n{solution['motive']}\n{solution['method']}"


def run_command(game: Game, line: str) -> str:
    """Turn one typed line into one engine call, and the result into text."""
    command, _, target = line.strip().lower().partition(" ")
    target = target.strip().replace(" ", "_")  # so "search courtyard well" works

    if command == "search":
        result = game.search_location(target)
        clues = [f"  [{clue['id']}] {clue['text']}" for clue in result["clues"]]
        return "\n".join([result["description"], *clues])
    if command == "examine":
        return game.examine_evidence(target)["text"]
    if command == "question":
        result = game.question_suspect(target)
        return f'{result["suspect"]}: "{result["reply"]}"'
    if command == "check":
        return game.check_alibi(target)["result"]
    if command == "accuse":
        result = game.accuse(target)
        return f"Accuse {result['suspect']}? This ends the game. Type confirm or cancel."
    if command == "confirm":
        game.confirm_accusation()
        return describe_ending(game)
    if command == "cancel":
        game.cancel_accusation()
        return "You lower your finger. Nobody breathes out."
    if command == "look":
        return describe_game(game)
    return HELP


def main() -> None:
    game = Game(load_case(CASE_PATH))
    print(f"\n{game.case.title}\n\n{game.case.intro}\n\n{describe_game(game)}\n\n{HELP}")
    while game.status == Status.PLAYING:
        try:
            line = input(f"\n[oil {game.oil_left}] > ")
        except (EOFError, KeyboardInterrupt):
            break
        if line.strip().lower() == "quit":
            break
        try:
            print(run_command(game, line))
        except GameError as error:
            print(error)


if __name__ == "__main__":
    main()
