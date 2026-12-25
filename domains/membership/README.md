# Membership

The membership domain owns cooperative-specific member profiles, formal membership episodes and global-user identity links.

The supported rejoin policy is:

- One active membership episode per member profile.
- Termination or suspension preserves the profile and historical episode.
- Rejoin creates a new membership episode for the existing profile.
- One global user can have one active identity link per cooperative.
- One member profile can have one active global identity link.

All tenant-owned membership tables use `cooperative_id`, RLS and composite foreign keys. Membership changes do not authorize operations by themselves; authorization is resolved in the `access` domain.
