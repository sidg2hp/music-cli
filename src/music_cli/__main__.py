from importlib.metadata import version


def main() -> None:
    print(version("music-cli"))


if __name__ == "__main__":
    main()
