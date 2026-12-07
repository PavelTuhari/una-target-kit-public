# Comparatie randuri exportate (jurnalul arhivei) / importate (jurnalul impdp pe testdb) — numai citire
cd /opt/db/oracle/admin/testdb/dpdump
ex() { iconv -f cp1251 -t utf-8 | grep -E '^\. \. ' | sed -E 's/^\. \. [^ ]+ +(\S+).* ([0-9]+) [^ ]+$/\1 \2/' | sort; }
7za e -so /mnt/md4/backups/proddb_schemas/CLIENT_2026-11-12_20-29.7z CLIENT_2026-11-12_20-29.log 2>/dev/null | ex > /tmp/client_exp.rows
ex < CLIENT_2026-11-12_20-29_imp_dev.log > /tmp/client_imp.rows
wc -l /tmp/client_exp.rows /tmp/client_imp.rows
echo "diff lines: $(diff /tmp/client_exp.rows /tmp/client_imp.rows | grep -c '^[<>]')"
diff /tmp/client_exp.rows /tmp/client_imp.rows | head -20
awk '{s+=$2} END {print "rows exported total: " s}' /tmp/client_exp.rows
awk '{s+=$2} END {print "rows imported total: " s}' /tmp/client_imp.rows
rm -f /tmp/client_exp.rows /tmp/client_imp.rows
