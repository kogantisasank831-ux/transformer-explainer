SELECT id, body FROM articles WHERE tenant=:tenant AND deleted=0 ORDER BY id
