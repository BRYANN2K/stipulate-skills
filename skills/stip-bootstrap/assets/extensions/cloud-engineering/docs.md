# cloud-engineering — docs

## Readers and their needs

- **Operators**: architecture diagram matching live inventory plus exact-command procedures to restore (with expected duration and verification query), rotate secrets, rebuild an environment from code, and tear one down.
- **Cost owner**: expected-load cost estimate, budget alert thresholds and recipients, autoscaling components, and hard spend/scale caps.
- **Developers**: how to obtain non-prod access, inventory of config/secret names and stores (values stay in the store), and explicit environment differences.
- **Ship step**: target environment, required resources, and human-only steps (accounts, billing, domain, DNS, OAuth registrations) with how to verify each.
- **Future maintainers**: decision records for one-way doors (provider, region, data location, managed-service choice, RTO/RPO) stating reversal cost.
