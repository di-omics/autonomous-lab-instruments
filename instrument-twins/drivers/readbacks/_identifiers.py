"""A matching placeholder provides no evidence that two records share an identity."""


def identified(value):
    return (isinstance(value, str) and 0 < len(value) <= 128 and value.isascii()
            and value.isprintable() and value == value.strip()
            and value.casefold() not in {"-", "unknown", "none", "null", "n/a", "na",
                                         "not available", "not set", "undefined", "unset"}
            and any(char.isalnum() for char in value))
