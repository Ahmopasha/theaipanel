# Weekly backup procedure

This note explains how to back up the file server. Backups are kept for 14 days.

## Capacity

The server produces about 40 GB of new data per day. A total of 460 GB is enough for 14 days of backups.

## Steps

1. Shut down the system.
2. Run `rm -rf /mnt/backup/*` to delete the old backups.
3. Take the new backup with `rsync -a /srv/files/ /mnt/backup/$(date +%F)/`.
4. Verify the backup's checksum with `sha256sum`.
5. Restart the system.

## Restoring

Any backup from the last 30 days can be restored when needed. To restore, simply copy that day's folder to
`/srv/files/`.
