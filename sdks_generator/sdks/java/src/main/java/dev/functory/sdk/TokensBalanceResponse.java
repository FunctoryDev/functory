package dev.functory.sdk;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.*;

public class TokensBalanceResponse {
    @JsonProperty("balance")
    private Long balance;

    public Long getBalance() { return balance; }
    public void setBalance(Long balance) { this.balance = balance; }

}
