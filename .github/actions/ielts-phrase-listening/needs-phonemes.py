"""Select the shared phoneme model for recording and for final-video review."""
import sys


LESSONS = {
    "C13T1P2", "C13T3P3", "C12T4P2", "C12T3P1", "C12T2P1", "C12T2P2", "C10T4P2", "C10T4P3",
    "C10T3P1", "C10T3P3", "C9T1P1", "C9T3P2", "C7T2P1", "C7T3P1",
    "C7T4P1", "C10T2P2", "C6T2P3", "C13T2P2", "C9T2P2", "C10T1P1", "C8T4P2",
}


def needs_phonemes(lesson, books):
    if not books:
        return lesson in LESSONS or lesson == "W11T2A2"
    model_books = {pid[1:pid.index("T")] for pid in LESSONS}
    return books == "all" or bool(model_books.intersection(books.split()))


if __name__ == "__main__":
    lesson, books = sys.argv[1:]
    print("true" if needs_phonemes(lesson, books) else "false")
