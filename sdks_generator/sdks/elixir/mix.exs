defmodule FunctorySdk.MixProject do
  use Mix.Project

  def project do
    [
      app: :functory_sdk,
      version: "0.1.0",
      elixir: "~> 1.14",
      deps: deps()
    ]
  end

  def application do
    [extra_applications: [:logger, :inets, :ssl]]
  end

  defp deps do
    [{:jason, "~> 1.4"}]
  end
end
