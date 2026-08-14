"""auxfreedom — a small, cloud-side client for AUX / AC Freedom air conditioners.

    from auxfreedom import AuxCloud
    from auxfreedom.control import AuxDevice, describe

    cloud = AuxCloud(region="eu")
    cloud.login("you@example.com", "password")
    fam = cloud.families()[0]
    dev = AuxDevice(cloud, cloud.devices(fam["familyid"])[0])
    print(describe(dev.get()))
"""

from .cloud import API_SERVERS, AuxCloud, AuxCloudError

__all__ = ["AuxCloud", "AuxCloudError", "API_SERVERS"]
