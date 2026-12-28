                elif name == "trail.sqlite3" and "trail" in tables:
                    if getattr(self, "_private_only", False):
                        con.execute("DELETE FROM trail WHERE private=1")
                    for eid in self._trail_ids:
                        con.execute("UPDATE trail SET parent='' WHERE parent=?", (eid,))
                        con.execute("UPDATE trail SET also='' WHERE also=?", (eid,))
                        con.execute("DELETE FROM trail WHERE id=?", (eid,))
                    if "ask" in tables and self._trail_ids:
                        marks = ",".join("?" for _ in self._trail_ids)
                        con.execute(f"DELETE FROM ask WHERE root IN ({marks})", tuple(self._trail_ids))
                elif name == "dhriti.sqlite3" and "query_eval_log" in tables and phrases:
                    cols = [r[1] for r in con.execute("PRAGMA table_info(query_eval_log)") if re.fullmatch(r"[A-Za-z_]+", r[1])]
                    text_cols = [c for c in cols if any(w in c.lower() for w in ("query", "text", "prompt"))]
                    if text_cols:
                        clause = " OR ".join(f'CAST("{c}" AS TEXT) LIKE ?' for c in text_cols)
                        con.execute("DELETE FROM query_eval_log WHERE " + clause, tuple("%" + p + "%" for p in phrases))