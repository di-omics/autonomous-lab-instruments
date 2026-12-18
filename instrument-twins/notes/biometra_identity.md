# Biometra TRobot II

This conditional binding compares a host-selected descriptor and a returned
serial against the same independent unit label. Use an already open, bounded
and exclusive session for the exact model. Do not use an unbound descriptor
or derive the expected serial from the response.

The [TRobot II integration](https://github.com/AD-SDL/biometra_module/blob/4431a61c9bf79fa09944b500d84016538a77430c/README.md)
identifies the SDK. Its library documentation lists the
[serial query and out parameter](https://github.com/AD-SDL/biometra_module/blob/4431a61c9bf79fa09944b500d84016538a77430c/biometra_node/BiometraLibrary/BiometraLibraryNet.xml#L50733-L50755),
[descriptor field](https://github.com/AD-SDL/biometra_module/blob/4431a61c9bf79fa09944b500d84016538a77430c/biometra_node/BiometraLibrary/BiometraLibraryNet.xml#L32909-L32911),
[communication result](https://github.com/AD-SDL/biometra_module/blob/4431a61c9bf79fa09944b500d84016538a77430c/biometra_node/BiometraLibrary/BiometraLibraryNet.xml#L49562-L49565)
and [nested state](https://github.com/AD-SDL/biometra_module/blob/4431a61c9bf79fa09944b500d84016538a77430c/biometra_node/BiometraLibrary/BiometraLibraryNet.xml#L64226-L64234).

The accepted Python projection is a pair of typed result and serial. The
adapter checks the independently confirmed assembly version and requires
an exact success enum with no nested error. Other projections are unsupported.
A match does not establish block status, performance or instrument firmware.
There is no discovery, connection setup, retry or state change.

[Tests](../tests/test_biometra_identity.py) use synthetic objects only. They
exercise the Python contract, including cancellation paired with a matching
serial. The installed vendor assembly and the Python bridge still need
independent verification. The older TRobot is outside this binding.
