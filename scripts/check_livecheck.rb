# typed: strict
# frozen_string_literal: true

require "json"

# Capture the real strategy without loading Homebrew or fetching the live URL.
# Only the local, trusted Cask is Ruby code. stdin is always parsed as JSON.
class CleanNestLivecheck
  attr_reader :stanzas

  def initialize
    @stanzas = {}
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
    @in_livecheck = true
    yield
  ensure
    @in_livecheck = false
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
    return @version unless value

    record(:version, value)
    @version = Version.new(Parts.new(value.split(",")))
  end

  def appdir
    "/Example Apps"
  end

  def url(value)
    record(@in_livecheck ? :livecheck_url : :url, value)
  end

  def record(stanza, value)
    raise "duplicate #{stanza}" if @stanzas.key?(stanza)

    @stanzas[stanza] = value
  end

  [:sha256, :name, :desc, :homepage, :depends_on, :pkg, :binary, :uninstall, :zap, :caveats].each do |stanza|
    define_method(stanza) { |value| record(stanza, value) }
  end
end

if $PROGRAM_NAME == __FILE__
  begin
    input = $stdin.read.force_encoding(Encoding::UTF_8)
    raise JSON::ParserError unless input.valid_encoding?

    release = JSON.parse(input)
  rescue JSON::ParserError
    warn "livecheck: invalid JSON"
    exit 2
  end
  versions = CleanNestLivecheck.new.versions(release) { |reason| warn "livecheck: #{reason}" }
  exit 1 if versions.empty?

  puts versions.fetch(0)
end
