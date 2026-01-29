package dev.functory.sdk;

import com.fasterxml.jackson.annotation.JsonValue;

public enum RunStatus {
    QUEUED("queued"),
    RUNNING("running"),
    COMPLETED("completed"),
    FAILED("failed"),
    CANCELED("canceled");

    private final String value;

    RunStatus(String value) { this.value = value; }

    @JsonValue
    public String getValue() { return value; }
}
