"""A short guide for the first admin: language, appearance and the assistant's provider."""

from prometheus.api import onboarding
from prometheus.features import Feature

feature = Feature(routers=(onboarding.router,))
