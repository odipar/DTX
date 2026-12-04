package org.dtx;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;

/**
 * doc/research.md against the results of the bench it reports.
 *
 * <p>{@code research/bench.py check} prints every table of the document and
 * every sentence that has a figure outside a table from
 * {@code research/results/}, and fails where the document lacks one. So a
 * figure edited in the document, or a result written again without the
 * document, fails here. The check reads text files: it runs neither the
 * emulator nor a packer.
 */
final class ResearchTest {

    @Test
    void theDocumentHasTheFiguresOfTheResults()
            throws IOException, InterruptedException {
        Process check = new ProcessBuilder("python3", "research/bench.py", "check")
                .directory(Rig.root().toFile()).redirectErrorStream(true).start();
        String printed = new String(check.getInputStream().readAllBytes(),
                StandardCharsets.UTF_8);
        assertEquals(0, check.waitFor(), printed);
    }
}
