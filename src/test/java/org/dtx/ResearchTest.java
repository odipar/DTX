package org.dtx;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;

/**
 * doc/research.md, and the section of doc/performance.md on DTX5 and DTX6
 * on twelve tunes, against the results of the bench they report.
 *
 * <p>{@code research/bench.py check} prints every table of the two documents
 * and every sentence that has a figure outside a table from
 * {@code research/results/}, and fails where a document lacks one. So a
 * figure edited in a document, or a result written again without the
 * document, fails here. The check reads text files: it runs neither the
 * emulator nor a packer.
 */
final class ResearchTest {

    @Test
    void theDocumentsHaveTheFiguresOfTheResults()
            throws IOException, InterruptedException {
        Process check = new ProcessBuilder("python3", "research/bench.py", "check")
                .directory(Rig.root().toFile()).redirectErrorStream(true).start();
        String printed = new String(check.getInputStream().readAllBytes(),
                StandardCharsets.UTF_8);
        assertEquals(0, check.waitFor(), printed);
    }
}
