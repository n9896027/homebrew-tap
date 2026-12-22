# typed: strict
# frozen_string_literal: true

require "minitest/autorun"
require_relative "../scripts/check_livecheck"

class CleanNestLivecheckTest < Minitest::Test
  def setup
    @check = CleanNestLivecheck.new
    @release = JSON.parse(File.read(File.join(__dir__, "fixtures/release.json")))
    @assets = @release.fetch("assets")
    @pkg = @assets.first
  end

  def assert_accepted
    assert_equal ["0.17.0,80"], @check.versions(@release)
    assert_equal ["0.17.0,80"], @check.versions(@release) { |reason| flunk reason }
  end

  def assert_rejected(reason, release = @release)
    assert_equal [], @check.versions(release)
    reasons = []
    assert_equal [], @check.versions(release) { |message| reasons << message }
    assert_equal [reason], reasons
  end

  def test_one_package_with_zip_and_checksums
    assert_accepted
  end

  def test_release_built_from_the_current_cask
    cask = @check.stanzas
    version = cask.fetch(:version)
    release = version.split(",").first
    @release["tag_name"] = "v#{release}"
    @pkg["name"] = cask.fetch(:pkg)
    @pkg["digest"] = "sha256:#{cask.fetch(:sha256)}"
    @pkg["browser_download_url"] = cask.fetch(:url)
    assert_equal [version], @check.versions(@release) { |reason| flunk reason }
  end

  def test_no_package
    @assets.delete(@pkg)
    assert_rejected "expected one pkg, got 0"
  end

  def test_multiple_packages_even_if_one_has_wrong_case_or_is_unfinished
    @assets << @pkg.merge("name" => "CleanNest-0.17.0-81.pkg")
    assert_rejected "expected one pkg, got 2"
    @assets[-1] = { "name" => "other.PKG", "state" => "starter" }
    assert_rejected "expected one pkg, got 2"
    @assets.unshift(@pkg.merge("name" => "other.pKg\n"))
    assert_rejected "expected one pkg, got 3"
  end

  def test_duplicate_packages_and_mixed_case_extensions_in_either_order
    @assets << @pkg.dup
    assert_rejected "expected one pkg, got 2"
    @assets.pop
    @assets.unshift(@pkg.merge("name" => "other.PkG"))
    assert_rejected "expected one pkg, got 2"
    @assets.shift
    @pkg["name"] = "CleanNest-0.17.0-80.pKg"
    assert_rejected "invalid pkg filename"
  end

  def test_upload_transition
    @pkg.delete("state")
    assert_rejected "state must be uploaded"
    %w[starter uploading].each do |state|
      @pkg["state"] = state
      assert_rejected "state must be uploaded"
    end
    @pkg["state"] = "uploaded"
    assert_accepted
  end

  def test_only_explicit_false_flags_permit_release
    invalid_flags = [nil, "false", 0, true]
    %w[draft prerelease].each do |flag|
      @release.delete(flag)
      assert_rejected "#{flag} must be false"
      invalid_flags.each do |value|
        @release[flag] = value
        assert_rejected "#{flag} must be false"
      end
      @release[flag] = false
      assert_accepted
    end
  end

  def test_missing_digest
    @pkg.delete("digest")
    assert_rejected "missing digest"
    @pkg["digest"] = nil
    assert_rejected "missing digest"
  end

  def test_digest_case_length_alphabet_and_anchors
    digest = @pkg.fetch("digest")
    [digest.sub("sha256", "SHA256"), digest.sub("abcdef", "ABCDEF"),
     digest.chop, "#{digest}0", "#{digest}\n", digest.sub("0", "g"), ""].each do |invalid|
      @pkg["digest"] = invalid
      assert_rejected "invalid lowercase sha256 digest"
    end
  end

  def test_digest_requires_a_single_sha256_prefix_and_string_value
    digest = @pkg.fetch("digest")
    hash = digest.split(":").last
    [hash, "sha256:#{digest}", "sha512:#{hash}", "sha256: #{hash}", "sha256:#{hash.upcase}",
     123, [digest], { "sha256" => hash }].each do |invalid|
      @pkg["digest"] = invalid
      assert_rejected "invalid lowercase sha256 digest"
    end
  end

  def test_missing_or_non_integer_filename_build
    ["", "-", "-+80", "--80", "-8.0", "-8e1", "-80beta", "-８０", "-80 "].each do |suffix|
      @pkg["name"] = "CleanNest-0.17.0#{suffix}.pkg"
      assert_rejected "invalid pkg filename"
    end
  end

  def test_new_build_with_matching_download_url
    @pkg["name"] = "CleanNest-0.17.0-101.pkg"
    @pkg["browser_download_url"] = "https://dl.cleannest.si/releases/download/v0.17.0/#{@pkg["name"]}"
    assert_equal ["0.17.0,101"], @check.versions(@release) { |reason| flunk reason }
  end

  def test_missing_or_malformed_download_url
    @pkg.delete("browser_download_url")
    assert_rejected "invalid pkg download URL"
    [nil, "", false, [], {}].each do |invalid|
      @pkg["browser_download_url"] = invalid
      assert_rejected "invalid pkg download URL"
    end
  end

  def test_download_origin_must_be_exact
    url = @pkg.fetch("browser_download_url")
    %w[http://dl.cleannest.si https://cleannest.si https://dl.cleannest.si.example.org
       https://dl.cleannest.si@example.org https://example.org@dl.cleannest.si
       https://dl.cleannest.si:8080 //dl.cleannest.si].each do |origin|
      @pkg["browser_download_url"] = url.sub("https://dl.cleannest.si", origin)
      assert_rejected "invalid pkg download URL"
    end
  end

  def test_download_path_must_match_tag_and_filename
    url = @pkg.fetch("browser_download_url")
    [url.sub("v0.17.0", "v0.16.0"), url.sub("-80.pkg", "-81.pkg"), url.sub(".pkg", ".PKG"),
     url.sub("download/", "download/../"), "#{url}?redirect=1", "#{url}#other", "#{url}\n"].each do |invalid|
      @pkg["browser_download_url"] = invalid
      assert_rejected "invalid pkg download URL"
    end
  end

  def test_filename_must_match_download_template_exactly
    %W[cleannest-0.17.0-80.pkg CleanNest-0.17.0-80.PKG CleanNest-v0.17.0-80.pkg
       CleanNest_0.17.0_80.pkg CleanNest.0.17.0.80.pkg CleanNest-0.17-80.pkg
       CleanNest-0.17.0.1-80.pkg CleanNest-0.17.0-arm64.pkg
       dir/CleanNest-0.17.0-80.pkg prefix\nCleanNest-0.17.0-80.pkg].each do |name|
      @pkg["name"] = name
      assert_rejected "invalid pkg filename"
    end
  end

  def test_tag_mismatch
    @release.delete("tag_name")
    assert_rejected "tag mismatch"
    [nil, 17, "v0.16.0", "0.17.0", "V0.17.0", "v0.17.0\n", "v0.17.0-80"].each do |tag|
      @release["tag_name"] = tag
      assert_rejected "tag mismatch"
    end
  end

  def test_malformed_release_or_asset_list
    assert_rejected "expected release object", []
    [nil, {}, [@pkg, nil], [@pkg, "other.pkg"]].each do |assets|
      assert_rejected "invalid assets", @release.merge("assets" => assets)
    end
  end

  def test_malformed_asset_cannot_hide_alongside_a_valid_package
    [{}, { "name" => nil }, { "name" => [] }, { "name" => 42 }, { "name" => " " }].each do |invalid|
      assert_rejected "invalid assets", @release.merge("assets" => [@pkg, invalid])
    end
  end
end
