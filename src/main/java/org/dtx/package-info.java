/**
 * Readers and writers for the table formats in {@code doc/SPEC.md}.
 * {@link org.dtx.Table} stores the values in memory by column.
 *
 * <p>{@link org.dtx.Dtx0} writes rows and {@link org.dtx.Dtx1} writes
 * columns. {@link org.dtx.Dtx2} and {@link org.dtx.Dtx3} use ST4.
 * {@link org.dtx.Dtx4} reads and writes DTX4 to DTX6 with a MAAT stream
 * per live column. {@link org.dtx.Dtx7} uses one MAAT file per table.
 *
 * <p>{@link org.dtx.Packager} combines tables with a 68000 reader.
 */
@NullMarked
package org.dtx;

import org.jspecify.annotations.NullMarked;
