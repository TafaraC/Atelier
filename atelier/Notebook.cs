using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;


public class Page {
    public string id, kind, name, description;
    public string label { get; set; }
}
public class Book {
    public string name, summary, chapter;
    public bool texture;
    public Page[] pages;
    public Dictionary<string, Page[]> types;
    public Dictionary<string, string> labels;
}

public class Notebook {
    readonly Window window;
    readonly Book book;
    readonly string assets;
    readonly ListBox pages;
    readonly ComboBox types;
    readonly TextBox search;
    string chapter;

    object choice;

    T Find<T>(string name) where T: FrameworkElement { return (T)window.FindName(name); }
    BitmapImage ImageFile(string name) { return new BitmapImage(new Uri(Path.Combine(assets,name))); }

    Notebook(Book data, string directory) {
        book=data;
        assets=directory;
        using(var stream=File.OpenRead(Path.Combine(assets,"notebook.xaml")))
            window=(Window)XamlReader.Load(stream);
        pages=Find<ListBox>("Pages");
        types=Find<ComboBox>("Types");
        search=Find<TextBox>("Search");
        Find<TextBlock>("ProjectTitle").Text=book.name;
        Find<TextBlock>("Summary").Text=book.summary;
        var plate=Find<Border>("Plate");
        plate.OpacityMask=new ImageBrush(ImageFile("gatehouse.png")) { Stretch=Stretch.Uniform };
        if(book.texture) {
            FitLeaf(Find<Grid>("LeftPaper"), "leaf_left.png");
            FitLeaf(Find<Grid>("RightPaper"), "leaf_right.png");
        }
        Find<TextBlock>("RunningTitle").Text=book.name;
        window.SizeChanged+=(s,e)=>ArrangeSpread(e.NewSize.Width);
        ArrangeSpread(window.Width);
        foreach(var key in book.labels.Keys)
            Find<Button>(key).Background=new ImageBrush(ImageFile("tab_"+key+".png")) { Stretch=Stretch.Fill };
        foreach(var key in book.labels.Keys) {
            var kind=key;
            Find<Button>(key).Click+=(s,e)=>SetChapter(kind);
        }
        search.TextChanged+=(s,e)=>Filter();
        pages.SelectionChanged+=(s,e)=>{
            var row=pages.SelectedItem as Page;
            Find<TextBlock>("Preview").Text=row==null?"":row.description;
        };
        pages.DisplayMemberPath="label";
        types.DisplayMemberPath="label";
        pages.MouseDoubleClick+=(s,e)=>{
            if(ItemsControl.ContainerFromElement(pages,e.OriginalSource as DependencyObject)!=null) Open();
        };
        pages.KeyDown+=(s,e)=>{ if(e.Key==Key.Enter) {e.Handled=true;Open();} };
        Find<Button>("Open").Click+=(s,e)=>Open();
        Find<Button>("New").Click+=(s,e)=>Finish("new",((Page)types.SelectedItem).kind);
        Find<Button>("Projects").Click+=(s,e)=>Finish("projects","");
        Find<Button>("Actions").Click+=(s,e)=>Finish("actions","");
        SetChapter(book.chapter);

        Find<Button>("Example").Click+=(s,e)=>Finish("example","");
    }
    void ArrangeSpread(double width) {
        bool compact=width<900;
        Find<Grid>("Spread").ColumnDefinitions[0].Width=new GridLength(compact?0:1, GridUnitType.Star);
        Find<Grid>("FrontPage").Visibility=compact?Visibility.Collapsed:Visibility.Visible;
        Find<Grid>("LeftPaper").Visibility=compact?Visibility.Collapsed:Visibility.Visible;
        Find<TextBlock>("RunningTitle").Visibility=compact?Visibility.Visible:Visibility.Collapsed;
    }
    void FitLeaf(Grid target,string file) {
        var bitmap=ImageFile(file);
        int[] x={0,54,bitmap.PixelWidth-54,bitmap.PixelWidth};
        int[] y={0,54,bitmap.PixelHeight-54,bitmap.PixelHeight};
        for(int i=0;i<3;i++) {
            var size=i==1?new GridLength(1,GridUnitType.Star):new GridLength(22);
            target.ColumnDefinitions.Add(new ColumnDefinition {Width=size});
            target.RowDefinitions.Add(new RowDefinition {Height=size});
        }
        for(int row=0;row<3;row++) for(int col=0;col<3;col++) {
            var tile=new Image {Stretch=Stretch.Fill,Source=new CroppedBitmap(bitmap,
                new Int32Rect(x[col],y[row],x[col+1]-x[col],y[row+1]-y[row]))};
            Grid.SetColumn(tile,col);
            Grid.SetRow(tile,row);
            target.Children.Add(tile);
        }
    }
    void SetChapter(string kind) {
        chapter=kind;
        Find<TextBlock>("Section").Text=book.labels[kind];
        types.ItemsSource=book.types[kind];
        types.SelectedIndex=0;
        foreach(string key in book.labels.Keys)
            Find<Button>(key).FontWeight=key==kind?FontWeights.Bold:FontWeights.Normal;
        search.Clear();
        Filter();
    }
    void Filter() {
        var kinds=book.types[chapter].Select(t=>t.kind);
        var rows=book.pages.Where(p=>kinds.Contains(p.kind) && p.name.IndexOf(search.Text.Trim(),StringComparison.OrdinalIgnoreCase)>=0).ToList();
        pages.ItemsSource=rows;
        pages.SelectedIndex=rows.Count>0?0:-1;
        Find<Button>("Open").IsEnabled=rows.Count>0;
        Find<TextBlock>("Empty").Text=rows.Count>0?"":search.Text.Length>0?"No matching pages.":"Choose a page type below to create your first entry.";
    }
    void Open() {
        var row=pages.SelectedItem as Page;
        if(row!=null) Finish("open",row.id);
    }
    void Finish(string action,string value) {
        choice=new {action,value,chapter};
        window.Close();
    }
    [STAThread] public static int Main(string[] args) {
        try {
            Console.OutputEncoding=new UTF8Encoding(false);
            var serializer=new JavaScriptSerializer {MaxJsonLength=int.MaxValue};
            var app=new Notebook(serializer.Deserialize<Book>(Console.In.ReadToEnd()),args[0]);
            app.window.ShowDialog();
            if(app.choice!=null) Console.WriteLine(serializer.Serialize(app.choice));
            return 0;
        } catch(Exception e) {Console.Error.WriteLine(e.ToString());return 1;}
    }
}
