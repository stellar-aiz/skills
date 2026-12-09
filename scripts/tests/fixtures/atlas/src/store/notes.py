"""メモの保存。"""


class NoteStore:
    def save(self, note):
        return open("notes.db", "a").write(note)


class SqliteNotes(NoteStore):
    def load(self):
        return open("notes.db").read()
