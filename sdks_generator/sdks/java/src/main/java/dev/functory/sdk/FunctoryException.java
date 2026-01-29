package dev.functory.sdk;

public class FunctoryException extends RuntimeException {
    private final int statusCode;
    private final String detail;

    public FunctoryException(String message, int statusCode, String detail) {
        super(message);
        this.statusCode = statusCode;
        this.detail = detail;
    }

    public int getStatusCode() { return statusCode; }
    public String getDetail() { return detail; }
}
