-- The token is the secret in the recipient's link.
CREATE TABLE questionnaires (
  token TEXT PRIMARY KEY,
  repo TEXT NOT NULL,
  slug TEXT NOT NULL,
  title TEXT NOT NULL,
  recipient TEXT NOT NULL,
  done_at TEXT,
  -- The newest answer or Done mark that the owner has merged into the repo; '' before the first collect.
  collected_at TEXT NOT NULL DEFAULT '',
  UNIQUE (repo, slug)
);

CREATE TABLE answers (
  token TEXT NOT NULL REFERENCES questionnaires (token) ON DELETE CASCADE,
  question_id TEXT NOT NULL,
  -- JSON: an option label, a list of labels, a number, text, or null once cleared.
  value TEXT NOT NULL,
  note TEXT NOT NULL,
  at TEXT NOT NULL,
  PRIMARY KEY (token, question_id)
);
