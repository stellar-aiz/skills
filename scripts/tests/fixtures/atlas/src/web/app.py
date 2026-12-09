"""画面。"""
import os

from store.notes import NoteStore, SqliteNotes


class App:
    def __init__(self, store: NoteStore):
        self.store = store
        self.home = os.environ["HOME"]

    def debug(self):
        return SqliteNotes().load()


class Export:
    def run(self):
        home = os.environ["HOME"]
        return open("notes.db").read() + home
