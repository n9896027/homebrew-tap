# typed: strict
# frozen_string_literal: true

require "json"

# Capture the real strategy without loading Homebrew or fetching the live URL.
# Only the local, trusted Cask is Ruby code. stdin is always parsed as JSON.
class CleanNestLivecheck
  def initialize
    path = File.expand_path("../Casks/cleannest.rb", __dir__)
    instance_eval(File.read(path), path)
    raise "expected a two-argument JSON livecheck strategy" if @regex.nil? || @strategy&.arity != 2
  end

  def versions(release, &on_rejection)
    @strategy.call(release, @regex, &on_rejection)
  end

  private

  def cask(token)
    raise "unexpected cask" if token != "cleannest"

    yield
  end

  def livecheck
    yield
  end

  def regex(pattern)
    @regex = pattern
  end

  def strategy(type, &block)
    raise "expected strategy :json" if type != :json

    @strategy = block
  end

  # Supply only the stanzas needed to evaluate the surrounding Cask.
  Version = Struct.new(:csv)

  # Homebrew adds Array#second for version.csv.second.
  class Parts < Array
    def second
      self[1]
    end
  end

  def version(value = nil)
    @version = Version.new(Parts.new(value.split(","))) if value
    @version
  end

  [:sha256, :url, :name, :desc, :homepage, :depends_on, :pkg, :binary, :appdir, :uninstall, :zap].each do |stanza|
    define_method(stanza) { |*| nil }
  end
end

if $PROGRAM_NAME == __FILE__
  begin
    release = JSON.parse($stdin.read)
  rescue JSON::ParserError
    warn "livecheck: invalid JSON"
    exit 2
  end
  versions = CleanNestLivecheck.new.versions(release) { |reason| warn "livecheck: #{reason}" }
  exit 1 if versions.empty?

  puts versions.fetch(0)
end
