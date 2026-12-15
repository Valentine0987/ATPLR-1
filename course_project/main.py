"""Головний файл запуску консольного застосунку."""
import sys

from delivery_system.cli import main

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "config.json")
