DOMAIN = "hep_metering"

CONF_METERING_USERNAME = "metering_username"
CONF_METERING_PASSWORD = "metering_password"
CONF_OMM = "omm"
CONF_OMM_ADDRESS = "omm_address"
CONF_OMM_IS_CONSUMER = "omm_is_consumer"
CONF_OMM_IS_PRODUCER = "omm_is_producer"
CONF_ACCOUNT_USERNAME = "account_username"
CONF_ACCOUNT_PASSWORD = "account_password"
CONF_ACCOUNT_PROVIDER = "account_provider"
CONF_PLANNED_MONTHLY_PAYMENT = "planned_monthly_payment"

ACCOUNT_PROVIDER_HEPI = "hepi"
ACCOUNT_PROVIDER_ELEKTRA = "elektra"
ACCOUNT_PROVIDERS = (ACCOUNT_PROVIDER_HEPI, ACCOUNT_PROVIDER_ELEKTRA)

CONF_METERING_API_URL = "metering_api_url"
CONF_METERING_API_VERSION = "metering_api_version"
CONF_CUSTOM_METERING_API_URL = "custom_metering_api_url"

METERING_API_ROOT = "https://mjerenje.hep.hr/mjerenja"
DEFAULT_METERING_API_VERSION = "v1.1"
METERING_API_VERSIONS = ("v1.2", "v1.1", "v1")
METERING_API_URLS = tuple(
    f"{METERING_API_ROOT}/{version}/api" for version in METERING_API_VERSIONS
)
METERING_BASE_URL = f"{METERING_API_ROOT}/{DEFAULT_METERING_API_VERSION}/api"
ACCOUNT_BASE_URL = "https://mojracun.hep.hr/hepi/api"
ELEKTRA_BASE_URL = "https://mojracun.hep.hr/elektra/v1/api"
