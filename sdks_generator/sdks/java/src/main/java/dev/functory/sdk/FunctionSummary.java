package dev.functory.sdk;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.*;

public class FunctionSummary {
    @JsonProperty("id")
    private String id;

    @JsonProperty("namespace")
    private String namespace;

    @JsonProperty("name")
    private String name;

    @JsonProperty("visibility")
    private Visibility visibility;

    @JsonProperty("created_at")
    private String createdAt;

    @JsonProperty("tenant_id")
    private String tenantId;

    @JsonProperty("description")
    private String description;

    @JsonProperty("keywords")
    private List<Object> keywords;

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getNamespace() { return namespace; }
    public void setNamespace(String namespace) { this.namespace = namespace; }

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }

    public Visibility getVisibility() { return visibility; }
    public void setVisibility(Visibility visibility) { this.visibility = visibility; }

    public String getCreatedAt() { return createdAt; }
    public void setCreatedAt(String createdAt) { this.createdAt = createdAt; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) { this.tenantId = tenantId; }

    public String getDescription() { return description; }
    public void setDescription(String description) { this.description = description; }

    public List<Object> getKeywords() { return keywords; }
    public void setKeywords(List<Object> keywords) { this.keywords = keywords; }

}
