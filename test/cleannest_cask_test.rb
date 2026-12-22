# typed: strict
# frozen_string_literal: true

require "minitest/autorun"
require_relative "../scripts/check_livecheck"

class CleanNestCaskTest < Minitest::Test
  def setup
    @stanzas = CleanNestLivecheck.new.stanzas
  end

  def test_download_and_livecheck_endpoints
    version = @stanzas.fetch(:version)
    assert_match(/\A\d+\.\d+\.\d+,\d+\z/, version)
    release, build = version.split(",")
    filename = "CleanNest-#{release}-#{build}.pkg"
    assert_equal filename, @stanzas.fetch(:pkg)
    assert_equal "https://dl.cleannest.si/releases/download/v#{release}/#{filename}", @stanzas.fetch(:url)
    assert_equal "https://dl.cleannest.si/releases/latest.json", @stanzas.fetch(:livecheck_url)
    assert_match(/\A[0-9a-f]{64}\z/, @stanzas.fetch(:sha256))
  end

  def test_macos_requirement_and_cli_in_configured_appdir
    assert_equal({ macos: :sonoma }, @stanzas.fetch(:depends_on))
    assert_equal "/Example Apps/CleanNest.app/Contents/Helpers/cleannest", @stanzas.fetch(:binary)
  end

  def test_uninstall_only_quits_user_processes_and_removes_the_package
    expected = {
      quit:    %w[com.zone.cleannest com.zone.cleannest.loginitem],
      pkgutil: "com.zone.cleannest.pkg",
    }
    assert_equal expected, @stanzas.fetch(:uninstall)
  end

  def test_zap_only_trashes_known_user_library_paths
    paths = [
      "~/Library/Application Support/CleanNest",
      "~/Library/Caches/CleanNest",
      "~/Library/Caches/com.zone.cleannest",
      "~/Library/Preferences/com.zone.cleannest.plist",
      "~/Library/Saved Application State/com.zone.cleannest.savedState",
    ]
    assert_equal({ trash: paths }, @stanzas.fetch(:zap))
  end

  def test_helper_recovery_and_removal_instructions
    text = @stanzas.fetch(:caveats).split.join(" ")
    assert_includes text, "com.zone.cleannest.thermal-helper"
    assert_includes text, "recovery journal"
    assert_includes text, "return fan control to AppleSMC automatically"
    assert_includes text, "all fans are back in automatic mode"
    assert_includes text, "Do not force-stop the helper or delete its journal"
    assert_includes text, "unregister the helper before uninstalling"
    refute_includes text, "launchctl"
  end
end
