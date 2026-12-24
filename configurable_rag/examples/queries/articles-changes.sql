SELECT id, body, change_seq, deleted FROM articles
WHERE tenant=:tenant AND change_seq>=:after_seq ORDER BY change_seq, id
