# 0003: Check consent at query time, from the TC string

Copying consent into each app's data goes stale. The gateway decodes the end user's TCF v2 string on each call
and keeps only users who granted every TCF purpose the internal purpose needs. A string that does not decode
is treated as no consent. The decoder is checked field by field against the IAB reference library.
