BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS accounts(
 w TEXT, u TEXT, display TEXT NOT NULL, token TEXT UNIQUE, rev INTEGER NOT NULL DEFAULT 0,
 PRIMARY KEY(w,u)
);
CREATE TABLE IF NOT EXISTS sessions(
 w TEXT, u TEXT, id TEXT, title TEXT NOT NULL, created TEXT NOT NULL,
 PRIMARY KEY(w,u,id), FOREIGN KEY(w,u) REFERENCES accounts
);
CREATE TABLE IF NOT EXISTS messages(
 w TEXT, u TEXT, id TEXT, session TEXT, text TEXT, response TEXT, created TEXT,
 PRIMARY KEY(w,u,id), FOREIGN KEY(w,u,session) REFERENCES sessions
);
CREATE TABLE IF NOT EXISTS preferences(
 w TEXT, u TEXT, id TEXT, scope TEXT, style TEXT, status TEXT, source TEXT, start TEXT,
 stop TEXT, recorded TEXT, replaces TEXT, deleted TEXT, PRIMARY KEY(w,u,id),
 FOREIGN KEY(w,u,source) REFERENCES messages
);
CREATE UNIQUE INDEX IF NOT EXISTS active_scope ON preferences(w,u,scope) WHERE status='active';
CREATE TABLE IF NOT EXISTS policies(
 w TEXT, id TEXT, doc TEXT, topic TEXT, label TEXT, version TEXT, person TEXT,
 start TEXT, stop TEXT, recorded TEXT, authority INTEGER, replaces TEXT, excerpt TEXT,
 origin TEXT, actor TEXT, embedding TEXT, PRIMARY KEY(w,id), UNIQUE(w,origin)
);
CREATE VIRTUAL TABLE IF NOT EXISTS words USING fts5(content);
CREATE TABLE IF NOT EXISTS runs(
 w TEXT, u TEXT, id TEXT, session TEXT, message TEXT, rev INTEGER, state TEXT,
 checkpoint TEXT, created TEXT, updated TEXT, PRIMARY KEY(w,u,id),
 FOREIGN KEY(w,u,session) REFERENCES sessions, FOREIGN KEY(w,u,message) REFERENCES messages
);
CREATE INDEX IF NOT EXISTS history ON runs(w,u,session,message);
CREATE TABLE IF NOT EXISTS events(
 w TEXT, u TEXT, id TEXT, kind TEXT, origin TEXT, recorded TEXT,
 PRIMARY KEY(w,u,id), UNIQUE(w,u,kind,origin)
);
PRAGMA user_version=1;
COMMIT;
