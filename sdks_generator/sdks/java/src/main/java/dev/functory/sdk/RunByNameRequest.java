package dev.functory.sdk;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.*;

public class RunByNameRequest {
    @JsonProperty("inputs")
    private Map<String, Object> inputs;

    public Map<String, Object> getInputs() { return inputs; }
    public void setInputs(Map<String, Object> inputs) { this.inputs = inputs; }

}
