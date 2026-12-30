import argparse
import json
from .report import ROOT, evaluate, build, fmt


def main():
    parser = argparse.ArgumentParser(description='Score proposed call locations offline')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--score', metavar='FILE', type=argparse.FileType('r', encoding='utf-8'))
    mode.add_argument('--build', action='store_true', help='Refresh the bundled demo and examples')
    options = parser.parse_args()
    if options.build:
        for location, data in build().items():
            (ROOT / location).write_text(data, encoding='utf-8', newline='\n')
            print(location)
        return
    try:
        if options.score:
            with options.score as source:
                guesses = json.load(source)
            if guesses is None:
                raise ValueError('Supply a JSON array')
            report, _ = evaluate(guesses)
        else:
            report, _ = evaluate()
    except ValueError as exc:
        parser.error(str(exc))
    print(fmt(report), end='')


if __name__ == '__main__':
    main()
