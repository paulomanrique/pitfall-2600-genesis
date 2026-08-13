CC ?= clang
PYTHON ?= python3
SGDK_DOCKER_IMAGE ?= ghcr.io/stephane-d/sgdk:latest
BUILD_DIR := tests/out

.PHONY: verify-baseline test-host test-lfsr test-game validate-remaster validate-pc-assets build-rom-docker-experimental clean-rom-intermediates clean-host

verify-baseline: test-host validate-remaster
	@echo "baseline verification OK"

test-host: test-lfsr test-game

test-lfsr:
	@mkdir -p $(BUILD_DIR)
	$(CC) -DLFSR_ONLY -Isrc -Itests -o $(BUILD_DIR)/test_lfsr tests/test_lfsr.c
	$(PYTHON) tools/lfsr_ref.py > $(BUILD_DIR)/rooms_py.txt
	./$(BUILD_DIR)/test_lfsr > $(BUILD_DIR)/rooms_c.txt
	diff -u $(BUILD_DIR)/rooms_py.txt $(BUILD_DIR)/rooms_c.txt

test-game:
	@mkdir -p $(BUILD_DIR)
	$(CC) -DHOST_TEST -Isrc -Itests -o $(BUILD_DIR)/host_sim \
		tests/host_sim.c src/game.c src/room.c src/sound.c src/gen/assets.c
	./$(BUILD_DIR)/host_sim

validate-remaster:
	@for d in remaster/harry remaster/objects remaster/props remaster/bgskin; do \
		echo "== $$d =="; \
		(cd "$$d" && $(PYTHON) check.py); \
	done

validate-pc-assets:
	$(PYTHON) tools/check_pc_assets.py

build-rom-docker-experimental: clean-rom-intermediates
	docker run --rm --user "$$(id -u):$$(id -g)" -v "$(CURDIR):/src" $(SGDK_DOCKER_IMAGE)
	sha256sum out/rom.bin

clean-rom-intermediates:
	@if [ -d out ]; then \
		find out -type f \( \
			-name "*.d" -o -name "*.o" -o -name "*.lst" -o \
			-name "rom.out" -o -name "rom.nm" -o -name "rom.wch" -o \
			-name "cmd_" -o -name "rom_head.bin" \
		\) -delete; \
	fi

clean-host:
	rm -rf $(BUILD_DIR)
