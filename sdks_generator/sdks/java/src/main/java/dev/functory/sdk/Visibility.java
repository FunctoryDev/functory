package dev.functory.sdk;

import com.fasterxml.jackson.annotation.JsonValue;

public enum Visibility {
    PRIVATE("private"),
    MONETIZED("monetized"),
    OPEN_SOURCE("open_source"),
    SOURCE_AVAILABLE("source_available");

    private final String value;

    Visibility(String value) { this.value = value; }

    @JsonValue
    public String getValue() { return value; }
}
