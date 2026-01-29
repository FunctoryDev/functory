package dev.functory.sdk;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.*;

public class RunResult {
    @JsonProperty("run_id")
    private String runId;

    @JsonProperty("status")
    private RunStatus status;

    @JsonProperty("result")
    private Map<String, Object> result;

    @JsonProperty("stdout")
    private String stdout;

    @JsonProperty("stderr")
    private String stderr;

    @JsonProperty("started_at")
    private String startedAt;

    @JsonProperty("finished_at")
    private String finishedAt;

    @JsonProperty("billed_seconds")
    private Double billedSeconds;

    public String getRunId() { return runId; }
    public void setRunId(String runId) { this.runId = runId; }

    public RunStatus getStatus() { return status; }
    public void setStatus(RunStatus status) { this.status = status; }

    public Map<String, Object> getResult() { return result; }
    public void setResult(Map<String, Object> result) { this.result = result; }

    public String getStdout() { return stdout; }
    public void setStdout(String stdout) { this.stdout = stdout; }

    public String getStderr() { return stderr; }
    public void setStderr(String stderr) { this.stderr = stderr; }

    public String getStartedAt() { return startedAt; }
    public void setStartedAt(String startedAt) { this.startedAt = startedAt; }

    public String getFinishedAt() { return finishedAt; }
    public void setFinishedAt(String finishedAt) { this.finishedAt = finishedAt; }

    public Double getBilledSeconds() { return billedSeconds; }
    public void setBilledSeconds(Double billedSeconds) { this.billedSeconds = billedSeconds; }

}
