package dev.functory.sdk;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.*;

public class SearchResponse {
    @JsonProperty("items")
    private List<FunctionSummary> items;

    public List<FunctionSummary> getItems() { return items; }
    public void setItems(List<FunctionSummary> items) { this.items = items; }

}
