import java.io.File;
import java.util.Arrays;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.pdmodel.PDDocumentInformation;
import org.apache.pdfbox.pdmodel.PDPage;
import org.apache.pdfbox.text.PDFTextStripper;

/**
 * Shows what can be read from an e-way bill print: its text, when the PDF was made, and how many image objects each page
 * holds. With --find it also says whether a number is printed in the PDF (spaces ignored).
 *
 * The output can hold a customer's name and GSTIN: read it on screen, never commit or paste it.
 *
 * Run (PDFBox 2.0.x jars from the local Maven repository; use ':' instead of ';' outside Windows):
 *   M=~/.m2/repository
 *   java -cp "$M/org/apache/pdfbox/pdfbox/2.0.24/pdfbox-2.0.24.jar;$M/org/apache/pdfbox/fontbox/2.0.24/fontbox-2.0.24.jar;$M/commons-logging/commons-logging/1.3.5/commons-logging-1.3.5.jar" \
 *     EwaybillPdfText.java [--find 123456789012] [--quiet] file.pdf ...
 */
public class EwaybillPdfText {
    public static void main(String[] args) throws Exception {
        int f = Arrays.asList(args).indexOf("--find");
        String number = f >= 0 ? args[f + 1].replaceAll("[^0-9]", "") : null;
        boolean quiet = Arrays.asList(args).contains("--quiet");
        for (int i = 0; i < args.length; i++) {
            if (args[i].startsWith("--") || (f >= 0 && i == f + 1)) {
                continue;
            }
            File file = new File(args[i]);
            try (PDDocument doc = PDDocument.load(file)) {
                String text = new PDFTextStripper().getText(doc);
                PDDocumentInformation info = doc.getDocumentInformation();
                int images = 0;
                for (PDPage page : doc.getPages()) {
                    for (var name : page.getResources().getXObjectNames()) {
                        images += page.getResources().isImageXObject(name) ? 1 : 0;
                    }
                }
                System.out.println("=== " + file.getName() + " pages=" + doc.getNumberOfPages()
                        + " textChars=" + text.strip().length() + " images=" + images + " created="
                        + (info.getCreationDate() == null ? null : info.getCreationDate().toInstant()));
                if (number != null) {
                    // Spaces dropped first: the slip prints "1234 5678 9012" and, under the barcode, 123456789012.
                    System.out.println("contains " + number + ": " + text.replaceAll("\s", "").contains(number));
                }
                if (!quiet) {
                    System.out.println(text);
                }
            }
        }
    }
}
