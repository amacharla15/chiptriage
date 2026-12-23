# Saves failure groups and keeps their status up to date.


def pick_group(db, run_id, position, bad_commit, names):
    # the same bug from an earlier run
    row = db.execute("select g.id, g.status, c.position from failure_groups g"
                     " left join commits c on c.sha = g.fixed_commit where g.first_bad_commit = %s",
                     (bad_commit,)).fetchone()
    if row:
        group_id, status, fixed_position = row
        if status == "fixed" and position > fixed_position:
            reopen(db, group_id, bad_commit)
        return group_id

    # a fixed group with the same signature has come back
    row = db.execute("select g.id from failure_groups g join commits c on c.sha = g.fixed_commit"
                     " where g.status = 'fixed' and g.signatures && %s and c.position < %s"
                     " order by c.position desc limit 1", (names, position)).fetchone()
    if row:
        reopen(db, row[0], bad_commit)
        return row[0]

    # new. the author of the bad commit owns it until someone changes that.
    return db.execute("insert into failure_groups (signatures, first_bad_commit, first_run_id, owner_id)"
                      " select %s, c.sha, %s, o.id from commits c left join owners o on o.name = c.author"
                      " where c.sha = %s returning id", (names, run_id, bad_commit)).fetchone()[0]


def reopen(db, group_id, bad_commit):
    db.execute("update failure_groups set status = 'reopened', fixed_commit = null, first_bad_commit = %s"
               " where id = %s", (bad_commit, group_id))


def save_group(db, run_id, position, bad_commit, names):
    group_id = pick_group(db, run_id, position, bad_commit, names)
    db.execute("update failure_groups set signatures = array(select distinct unnest(signatures || %s) order by 1)"
               " where id = %s", (names, group_id))
    db.execute("update test_results set group_id = %s, first_bad_commit = %s"
               " where run_id = %s and signature = any(%s)", (group_id, bad_commit, run_id, names))


def close_fixed_groups(db, run_id, sha, position):
    # a group is fixed when every test it ever broke passes on a newer commit
    db.execute("""
        update failure_groups g set status = 'fixed', fixed_commit = %s
        where g.status <> 'fixed'
          and %s > (select max(c.position) from test_results t join runs r on r.id = t.run_id
                    join commits c on c.sha = r.commit_sha where t.group_id = g.id)
          and not exists (
            select 1 from test_results broken where broken.group_id = g.id and not exists (
              select 1 from test_results now
              where now.run_id = %s and now.test_id = broken.test_id and now.status = 'pass'))""",
               (sha, position, run_id))
