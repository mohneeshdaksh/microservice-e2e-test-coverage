import java.io.File;
import java.io.PrintWriter;
import java.lang.reflect.Field;
import java.util.List;

// Calls the analyzer's real analyze() for every jar and writes the collected paths (before RAD joining).
public class RawPaths {
    @SuppressWarnings("unchecked")
    public static void main(String[] a) throws Exception {
        Class<?> c = Class.forName("edu.baylor.StaticAnalyzerApplication");
        java.lang.reflect.Method analyze = c.getDeclaredMethod("analyze", String.class, String.class);
        analyze.setAccessible(true);
        for (File jar : new File(a[0]).listFiles((d, n) -> n.endsWith(".jar")))
            analyze.invoke(null, jar.getAbsolutePath(), "com.cloudhubs.trainticket");
        Field f = c.getDeclaredField("allPossiblePathWithRestTemplate");
        f.setAccessible(true);
        try (PrintWriter out = new PrintWriter(a[1])) {
            for (String p : (List<String>) f.get(null)) out.println(p);
        }
    }
}
