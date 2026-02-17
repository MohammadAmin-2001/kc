## v1.3.0 (2026-02-07)

### Feat

- Add session IP validation during authentication to enhance security.
When SESSION_IP_CONSISTENCY_CHECK is enabled, the system decodes the
user token to extract the session ID (sid), retrieves the associated
Keycloak session, and compares the stored session IP address with the
current request IP address.

If the IP addresses do not match, the session is immediately terminated
using the Keycloak admin API, and authentication fails with an explicit
error message instructing the user to create a new session.
