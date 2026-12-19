"""Make a BDS_ADMIN_HASH value. Reads the password from stdin so it never appears in shell history.
usage: python3 hashpw.py < password-file"""
import hashlib, os, sys
pw = sys.stdin.readline().rstrip('\n')
if len(pw) < 12:
    sys.exit('use at least 12 characters')
salt = os.urandom(16)
n = 600000
print('pbkdf2_sha256:%d:%s:%s' % (n, salt.hex(), hashlib.pbkdf2_hmac('sha256', pw.encode(), salt, n).hex()))
